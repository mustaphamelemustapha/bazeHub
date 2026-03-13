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


def test_profile_update_and_trust_badge_visible(client):
    seller = register(client, "Seller", "seller-profile@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]

    profile_update = client.patch(
        "/api/profile",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "avatar_url": "https://example.com/avatar.jpg",
            "seller_bio": "I sell quality items to fellow students.",
            "department": "Computer Science",
            "level": "400",
        },
    )
    assert profile_update.status_code == 200
    user = profile_update.get_json()["user"]
    assert user["avatar_url"] == "https://example.com/avatar.jpg"
    assert user["seller_bio"] == "I sell quality items to fellow students."
    assert user["trust_badge"] == "New User"

    listing_create = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Gaming Headset",
            "description": "Clear microphone and sound",
            "category": "Electronics",
            "item_condition": "used",
            "price": 35000,
            "location": "Hostel B",
        },
    )
    listing_id = listing_create.get_json()["listing_id"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {seller_token}"})
    assert me.status_code == 200
    assert me.get_json()["user"]["trust_badge"] == "New Seller"

    listing_detail = client.get(f"/api/listings/{listing_id}")
    assert listing_detail.status_code == 200
    detail = listing_detail.get_json()["listing"]
    assert detail["seller_trust_badge"] == "New Seller"
    assert detail["avatar_url"] == "https://example.com/avatar.jpg"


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


def test_listing_image_upload_requires_cloudinary_on_vercel(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)
    monkeypatch.delenv("CLOUDINARY_API_KEY", raising=False)
    monkeypatch.delenv("CLOUDINARY_API_SECRET", raising=False)

    seller = register(client, "Seller", "seller-upload@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]

    create_listing = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Speaker",
            "description": "Bluetooth speaker",
            "category": "Electronics",
            "item_condition": "used",
            "price": 22000,
            "location": "Hostel B",
        },
    )
    listing_id = create_listing.get_json()["listing_id"]

    upload_response = client.post(
        f"/api/listings/{listing_id}/images",
        headers={"Authorization": f"Bearer {seller_token}"},
        content_type="multipart/form-data",
        data={"images": [(BytesIO(b"\x89PNG\r\n\x1a\nfakepng"), "speaker.png", "image/png")]},
    )
    assert upload_response.status_code == 501
    assert "require Cloudinary" in upload_response.get_json()["error"]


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

    admin_notifications = client.get(
        "/api/notifications",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_notifications.status_code == 200
    assert any(
        item["notif_type"] == "new_report"
        for item in admin_notifications.get_json()["notifications"]
    )

    non_admin_metrics = client.get("/api/admin/metrics", headers={"Authorization": f"Bearer {seller_token}"})
    assert non_admin_metrics.status_code == 403

    metrics = client.get("/api/admin/metrics", headers={"Authorization": f"Bearer {admin_token}"})
    assert metrics.status_code == 200
    assert "metrics" in metrics.get_json()

    reports = client.get("/api/admin/reports", headers={"Authorization": f"Bearer {admin_token}"})
    assert reports.status_code == 200
    assert len(reports.get_json()["reports"]) >= 1

    admin_offers = client.get("/api/admin/offers", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_offers.status_code == 200

    admin_transactions = client.get(
        "/api/admin/transactions", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert admin_transactions.status_code == 200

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


def test_notifications_read_and_read_all(client):
    seller = register(client, "Seller", "seller5@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]
    seller_id = seller.get_json()["user_id"]

    buyer = register(client, "Buyer", "buyer5@student.baze.edu.ng", "Buyer123!")
    buyer_token = buyer.get_json()["token"]

    chat_create = client.post(
        "/api/chats",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"seller_id": seller_id, "listing_id": None},
    )
    chat_id = chat_create.get_json()["chat_id"]

    client.post(
        f"/api/chats/{chat_id}/messages",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"body": "Interested in your item"},
    )

    notif_response = client.get(
        "/api/notifications",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert notif_response.status_code == 200
    data = notif_response.get_json()
    assert data["unread_count"] >= 2
    first_notification_id = data["notifications"][0]["id"]

    mark_read = client.patch(
        f"/api/notifications/{first_notification_id}/read",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert mark_read.status_code == 200

    mark_all = client.patch(
        "/api/notifications/read-all",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert mark_all.status_code == 200

    after_read_all = client.get(
        "/api/notifications",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert after_read_all.status_code == 200
    assert after_read_all.get_json()["unread_count"] == 0


def test_offer_flow_and_transaction(client):
    seller = register(client, "Seller", "seller6@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]
    seller_id = seller.get_json()["user_id"]

    buyer = register(client, "Buyer", "buyer6@student.baze.edu.ng", "Buyer123!")
    buyer_token = buyer.get_json()["token"]

    listing_resp = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Laptop Stand",
            "description": "Adjustable stand for desk setup",
            "category": "Accessories",
            "item_condition": "new",
            "price": 15000,
            "location": "Main Campus",
        },
    )
    listing_id = listing_resp.get_json()["listing_id"]

    offer_resp = client.post(
        "/api/offers",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={
            "listing_id": listing_id,
            "offered_price": 14000,
            "message": "Can pick up today.",
        },
    )
    assert offer_resp.status_code == 201
    offer_id = offer_resp.get_json()["offer_id"]

    seller_offers = client.get(
        "/api/offers",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert seller_offers.status_code == 200
    assert any(offer["id"] == offer_id for offer in seller_offers.get_json()["offers"])

    accept = client.patch(
        f"/api/offers/{offer_id}/status",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={"status": "accepted"},
    )
    assert accept.status_code == 200
    assert accept.get_json()["status"] == "accepted"

    listing_reserved = client.get(f"/api/listings/{listing_id}")
    assert listing_reserved.status_code == 200
    assert listing_reserved.get_json()["listing"]["status"] == "reserved"

    buyer_offers = client.get(
        "/api/offers",
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    assert buyer_offers.status_code == 200
    accepted_offer = next(
        offer for offer in buyer_offers.get_json()["offers"] if offer["id"] == offer_id
    )
    assert accepted_offer["status"] == "accepted"

    complete = client.post(
        "/api/transactions",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"offer_id": offer_id},
    )
    assert complete.status_code == 201

    listing_detail = client.get(f"/api/listings/{listing_id}")
    assert listing_detail.status_code == 200
    assert listing_detail.get_json()["listing"]["status"] == "sold"

    transactions = client.get(
        "/api/transactions",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert transactions.status_code == 200
    assert any(tx["listing_id"] == listing_id for tx in transactions.get_json()["transactions"])


def test_counter_offer_flow_auto_completion(client):
    seller = register(client, "Seller", "seller7@student.baze.edu.ng", "Seller123!")
    seller_token = seller.get_json()["token"]

    buyer = register(client, "Buyer", "buyer7@student.baze.edu.ng", "Buyer123!")
    buyer_token = buyer.get_json()["token"]

    listing_resp = client.post(
        "/api/listings",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={
            "title": "Graphic Calculator",
            "description": "Excellent condition",
            "category": "Electronics",
            "item_condition": "used",
            "price": 60000,
            "location": "Library",
        },
    )
    listing_id = listing_resp.get_json()["listing_id"]

    offer_resp = client.post(
        "/api/offers",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={
            "listing_id": listing_id,
            "offered_price": 52000,
            "message": "Can collect this week.",
        },
    )
    offer_id = offer_resp.get_json()["offer_id"]

    counter = client.post(
        f"/api/offers/{offer_id}/counter",
        headers={"Authorization": f"Bearer {seller_token}"},
        json={"offered_price": 56000, "message": "Best I can do."},
    )
    assert counter.status_code == 201
    counter_id = counter.get_json()["offer_id"]

    accept_counter = client.patch(
        f"/api/offers/{counter_id}/status",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"status": "accepted"},
    )
    assert accept_counter.status_code == 200
    assert accept_counter.get_json()["status"] == "completed"

    listing_detail = client.get(f"/api/listings/{listing_id}")
    assert listing_detail.status_code == 200
    assert listing_detail.get_json()["listing"]["status"] == "sold"
