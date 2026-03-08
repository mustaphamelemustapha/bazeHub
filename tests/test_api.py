from io import BytesIO

import pytest

from backend.app import create_app
from backend.db import db_cursor


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("BAZEHUB_DB_PATH", str(db_file))
    monkeypatch.setenv("BAZEHUB_JWT_SECRET", "test-secret")

    app = create_app()
    app.config.update(TESTING=True)

    with app.test_client() as test_client:
        yield test_client


def register(client, full_name, email, password):
    return client.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def make_admin(email):
    with db_cursor(commit=True) as cur:
        cur.execute("UPDATE users SET is_admin = 1 WHERE email = ?", (email,))


def test_register_login_me(client):
    response = register(client, "Ariana", "ariana@student.baze.edu.ng", "Ariana123!")
    assert response.status_code == 201
    token = response.get_json()["token"]

    login_response = login(client, "ariana@student.baze.edu.ng", "Ariana123!")
    assert login_response.status_code == 200

    me_response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_response.status_code == 200
    assert me_response.get_json()["user"]["email"] == "ariana@student.baze.edu.ng"


def test_register_rejects_non_baze_email(client):
    response = register(client, "External User", "user@gmail.com", "Password123!")
    assert response.status_code == 400
    assert "Only Baze University email addresses are allowed" in response.get_json()["error"]


def test_listing_search_and_favorites(client):
    seller = register(client, "Seller", "seller@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]

    buyer = register(client, "Buyer", "buyer@student.baze.edu.ng", "Buyer123!")
    buyer_token = buyer.get_json()["token"]

    create_listing = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Engineering Calculator",
            "description": "Casio scientific calculator",
            "category": "Electronics",
            "item_condition": "used",
            "price": 12000,
            "location": "Main Campus",
        },
    )

    assert create_listing.status_code == 201
    listing_id = create_listing.get_json()["listing_id"]

    search_response = client.get("/api/listings?search=calculator")
    assert search_response.status_code == 200
    assert len(search_response.get_json()["listings"]) == 1

    add_fav = client.post(
        f"/api/favorites/{listing_id}",
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    assert add_fav.status_code == 200

    favs = client.get("/api/favorites", headers={"Authorization": f"Bearer {buyer_token}"})
    assert favs.status_code == 200
    assert len(favs.get_json()["favorites"]) == 1


def test_chat_and_report(client):
    seller = register(client, "Seller", "seller2@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]
    seller_id = seller.get_json()["user_id"]

    buyer = register(client, "Buyer", "buyer2@student.baze.edu.ng", "Buyer123!")
    buyer_token = buyer.get_json()["token"]

    create_chat = client.post(
        "/api/chats",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"seller_id": seller_id, "listing_id": None},
    )
    assert create_chat.status_code == 201
    chat_id = create_chat.get_json()["chat_id"]

    msg = client.post(
        f"/api/chats/{chat_id}/messages",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"body": "Hello, is this still available?"},
    )
    assert msg.status_code == 201

    messages = client.get(
        f"/api/chats/{chat_id}/messages",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert messages.status_code == 200
    assert len(messages.get_json()["messages"]) == 1

    report = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={"target_type": "message", "target_id": 1, "reason": "Possible spam content"},
    )
    assert report.status_code == 201


def test_listing_image_upload_and_gallery_data(client):
    seller = register(client, "Seller", "seller3@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]

    create_listing = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Campus Bicycle",
            "description": "Good condition bicycle",
            "category": "Transport",
            "item_condition": "used",
            "price": 75000,
            "location": "Hostel C",
        },
    )
    assert create_listing.status_code == 201
    listing_id = create_listing.get_json()["listing_id"]

    upload_response = client.post(
        f"/api/listings/{listing_id}/images",
        headers={"Authorization": f"Bearer {seller_token}"},
        content_type="multipart/form-data",
        data={
            "images": [
                (BytesIO(b"\x89PNG\r\n\x1a\nfakepngdata"), "bike-1.png", "image/png"),
                (BytesIO(b"\x89PNG\r\n\x1a\nfakepngdata2"), "bike-2.png", "image/png"),
            ]
        },
    )
    assert upload_response.status_code == 201
    assert len(upload_response.get_json()["uploaded"]) == 2

    listing_detail = client.get(f"/api/listings/{listing_id}")
    assert listing_detail.status_code == 200
    assert len(listing_detail.get_json()["listing"]["images"]) == 2

    listings = client.get("/api/listings")
    assert listings.status_code == 200
    created_listing = next(item for item in listings.get_json()["listings"] if item["id"] == listing_id)
    assert created_listing["thumbnail_url"] is not None


def test_admin_dashboard_endpoints(client):
    admin_email = "adminuser@student.baze.edu.ng"
    admin_register = register(client, "Admin User", admin_email, "AdminUser123!")
    admin_token = admin_register.get_json()["token"]
    make_admin(admin_email)

    seller = register(client, "Seller", "seller4@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]

    listing_resp = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Desk Lamp",
            "description": "Bright reading lamp",
            "category": "Electronics",
            "item_condition": "used",
            "price": 18000,
            "location": "Hostel D",
        },
    )
    listing_id = listing_resp.get_json()["listing_id"]

    report_resp = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={"target_type": "listing", "target_id": listing_id, "reason": "Suspicious description"},
    )
    report_id = report_resp.get_json()["report_id"]

    non_admin_metrics = client.get("/api/admin/metrics", headers={"Authorization": f"Bearer {seller_token}"})
    assert non_admin_metrics.status_code == 403

    metrics = client.get("/api/admin/metrics", headers={"Authorization": f"Bearer {admin_token}"})
    assert metrics.status_code == 200
    assert "metrics" in metrics.get_json()

    reports = client.get("/api/admin/reports", headers={"Authorization": f"Bearer {admin_token}"})
    assert reports.status_code == 200
    assert len(reports.get_json()["reports"]) >= 1

    update_report = client.patch(
        f"/api/admin/reports/{report_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "resolved"},
    )
    assert update_report.status_code == 200
    assert update_report.get_json()["status"] == "resolved"

    update_listing_status = client.patch(
        f"/api/admin/listings/{listing_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "archived"},
    )
    assert update_listing_status.status_code == 200
    assert update_listing_status.get_json()["status"] == "archived"

    admin_page = client.get("/admin")
    assert admin_page.status_code == 200
