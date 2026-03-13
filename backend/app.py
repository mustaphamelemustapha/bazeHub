from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from flask import Flask, g, jsonify, render_template, request
from werkzeug.utils import secure_filename

from backend.auth import admin_required, auth_required, create_token, hash_password, verify_password
from backend.db import db_cursor, init_db, is_postgres


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static",
        static_url_path="/static",
    )

    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

    init_db()
    postgres_backend = is_postgres()
    uploads_dir = os.path.join(app.static_folder, "uploads")
    os.makedirs(uploads_dir, exist_ok=True)
    app.config["UPLOADS_DIR"] = uploads_dir

    allowed_image_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    cloudinary_enabled = all(
        [
            os.getenv("CLOUDINARY_CLOUD_NAME"),
            os.getenv("CLOUDINARY_API_KEY"),
            os.getenv("CLOUDINARY_API_SECRET"),
        ]
    )
    cloudinary_folder = os.getenv("CLOUDINARY_FOLDER", "bazehub")

    if cloudinary_enabled:
        import cloudinary

        cloudinary.config(
            cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
            api_key=os.getenv("CLOUDINARY_API_KEY"),
            api_secret=os.getenv("CLOUDINARY_API_SECRET"),
            secure=True,
        )

    def is_allowed_image(filename: str, mimetype: str) -> bool:
        suffix = Path(secure_filename(filename)).suffix.lower()
        return suffix in allowed_image_exts and mimetype.startswith("image/")

    def get_listing_images(listing_id: int) -> list[dict[str, str]]:
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT id, image_url
                FROM listing_images
                WHERE listing_id = ?
                ORDER BY id ASC
                """,
                (listing_id,),
            )
            rows = [dict(row) for row in cur.fetchall()]
        return rows

    def upload_image(file_storage) -> str:
        if cloudinary_enabled:
            import cloudinary.uploader

            try:
                result = cloudinary.uploader.upload(
                    file_storage,
                    folder=cloudinary_folder,
                    resource_type="image",
                )
                return result.get("secure_url") or result["url"]
            except Exception as exc:
                raise RuntimeError(f"Cloudinary upload failed: {exc}") from exc

        suffix = Path(secure_filename(file_storage.filename)).suffix.lower()
        filename = f"{uuid4().hex}{suffix}"
        target_path = os.path.join(app.config["UPLOADS_DIR"], filename)
        file_storage.save(target_path)
        return f"/static/uploads/{filename}"

    def create_notification(
        user_id: int,
        notif_type: str,
        title: str,
        body: str,
        entity_type: str | None = None,
        entity_id: int | None = None,
    ) -> None:
        auto_completed = False
        transaction_id = None
        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO notifications (user_id, notif_type, title, body, entity_type, entity_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, notif_type, title, body, entity_type, entity_id),
            )

    def insert_and_get_id(cur, base_sql: str, params: tuple) -> int:
        if postgres_backend:
            cur.execute(f"{base_sql} RETURNING id", params)
            row = cur.fetchone()
            if isinstance(row, dict):
                return int(row["id"])
            return int(row[0])
        cur.execute(base_sql, params)
        return int(cur.lastrowid)

    def finalize_transaction(cur, offer: dict, completed_by: int) -> int:
        transaction_id = insert_and_get_id(
            cur,
            """
            INSERT INTO transactions (listing_id, buyer_id, seller_id, offer_id, final_price, status, completed_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                offer["listing_id"],
                offer["buyer_id"],
                offer["seller_id"],
                offer["id"],
                offer["offered_price"],
                "completed",
                completed_by,
            ),
        )

        cur.execute("UPDATE listings SET status = 'sold' WHERE id = ?", (offer["listing_id"],))
        cur.execute(
            "UPDATE offers SET status = 'completed', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (offer["id"],),
        )
        cur.execute(
            """
            UPDATE offers
            SET status = 'rejected', updated_at = CURRENT_TIMESTAMP
            WHERE listing_id = ? AND id != ? AND status = 'pending'
            """,
            (offer["listing_id"], offer["id"]),
        )
        return transaction_id

    def get_user_trust_badge(user_id: int) -> str:
        with db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS count FROM listings WHERE seller_id = ?",
                (user_id,),
            )
            listing_count = cur.fetchone()["count"]

            cur.execute(
                "SELECT COUNT(*) AS count FROM reports WHERE target_type = 'user' AND target_id = ? AND status = 'open'",
                (user_id,),
            )
            open_user_reports = cur.fetchone()["count"]

        if listing_count >= 10 and open_user_reports == 0:
            return "Gold Seller"
        if listing_count >= 5 and open_user_reports <= 1:
            return "Silver Seller"
        if listing_count >= 1:
            return "New Seller"
        return "New User"

    @app.get("/")
    def index():
        return render_template("index.html", active_page="home", page_script="home.js")

    @app.get("/account")
    def account_page():
        return render_template("account.html", active_page="account", page_script="account.js")

    @app.get("/marketplace")
    def marketplace_page():
        return render_template(
            "marketplace.html", active_page="marketplace", page_script="marketplace.js"
        )

    @app.get("/favorites")
    def favorites_page():
        return render_template("favorites.html", active_page="favorites", page_script="favorites.js")

    @app.get("/chats")
    def chats_page():
        return render_template("chats.html", active_page="chats", page_script="chats.js")

    @app.get("/admin")
    def admin_page():
        return render_template("admin.html", active_page="admin", page_script="admin.js")

    @app.get("/notifications")
    def notifications_page():
        return render_template(
            "notifications.html",
            active_page="notifications",
            page_script="notifications.js",
        )

    @app.get("/orders")
    def orders_page():
        return render_template("orders.html", active_page="orders", page_script="orders.js")

    @app.get("/listing/<int:listing_id>")
    def listing_detail_page(listing_id: int):
        return render_template(
            "listing_detail.html",
            active_page="marketplace",
            page_script="listing_detail.js",
            listing_id=listing_id,
        )

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/api/auth/register")
    def register():
        payload = request.get_json(silent=True) or {}
        required = ["full_name", "email", "password"]
        missing = [field for field in required if not payload.get(field)]
        if missing:
            return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

        if len(payload["password"]) < 8:
            return jsonify({"error": "Password must be at least 8 characters"}), 400

        email = payload["email"].strip().lower()
        if "@" not in email:
            return jsonify({"error": "Invalid email"}), 400
        allowed_domains = {"student.baze.edu.ng", "baze.edu.ng", "bazeuniversity.edu.ng"}
        email_domain = email.split("@", 1)[1]
        if email_domain not in allowed_domains:
            return (
                jsonify(
                    {
                        "error": (
                            "Only Baze University email addresses are allowed "
                            "(example: name@student.baze.edu.ng)"
                        )
                    }
                ),
                400,
            )

        with db_cursor(commit=True) as cur:
            try:
                user_id = insert_and_get_id(
                    cur,
                    """
                    INSERT INTO users (full_name, email, password_hash, department, level, avatar_url, seller_bio)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        payload["full_name"].strip(),
                        email,
                        hash_password(payload["password"]),
                        payload.get("department", "").strip(),
                        payload.get("level", "").strip(),
                        "",
                        "",
                    ),
                )
            except Exception as exc:
                if "UNIQUE constraint failed" in str(exc):
                    return jsonify({"error": "Email already exists"}), 409
                raise

        token = create_token(user_id=user_id, email=email)
        return jsonify({"token": token, "user_id": user_id}), 201

    @app.post("/api/auth/login")
    def login():
        payload = request.get_json(silent=True) or {}
        email = payload.get("email", "").strip().lower()
        password = payload.get("password", "")
        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400

        with db_cursor() as cur:
            cur.execute("SELECT id, email, password_hash FROM users WHERE email = ?", (email,))
            user = cur.fetchone()

        if not user or not verify_password(password, user["password_hash"]):
            return jsonify({"error": "Invalid credentials"}), 401

        token = create_token(user_id=user["id"], email=user["email"])
        return jsonify({"token": token, "user_id": user["id"]})

    @app.get("/api/auth/me")
    @auth_required
    def me():
        user = dict(g.current_user)
        user["trust_badge"] = get_user_trust_badge(user["id"])
        return jsonify({"user": user})

    @app.patch("/api/profile")
    @auth_required
    def update_profile():
        payload = request.get_json(silent=True) or {}
        allowed = {"full_name", "department", "level", "avatar_url", "seller_bio"}
        updates = {k: v for k, v in payload.items() if k in allowed}
        if not updates:
            return jsonify({"error": "No valid profile fields supplied"}), 400

        if "full_name" in updates:
            full_name = str(updates["full_name"]).strip()
            if not full_name:
                return jsonify({"error": "full_name cannot be empty"}), 400
            updates["full_name"] = full_name

        if "avatar_url" in updates:
            avatar_url = str(updates["avatar_url"]).strip()
            if avatar_url and not (
                avatar_url.startswith("http://")
                or avatar_url.startswith("https://")
                or avatar_url.startswith("/static/")
            ):
                return jsonify({"error": "avatar_url must be an absolute URL or /static path"}), 400
            updates["avatar_url"] = avatar_url

        if "seller_bio" in updates:
            seller_bio = str(updates["seller_bio"]).strip()
            if len(seller_bio) > 280:
                return jsonify({"error": "seller_bio must be 280 characters or less"}), 400
            updates["seller_bio"] = seller_bio

        if "department" in updates:
            updates["department"] = str(updates["department"]).strip()
        if "level" in updates:
            updates["level"] = str(updates["level"]).strip()

        fields = ", ".join([f"{key} = ?" for key in updates.keys()])
        values = list(updates.values()) + [g.current_user["id"]]
        with db_cursor(commit=True) as cur:
            cur.execute(f"UPDATE users SET {fields} WHERE id = ?", tuple(values))

        with db_cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name, email, department, level, avatar_url, seller_bio, is_admin
                FROM users
                WHERE id = ?
                """,
                (g.current_user["id"],),
            )
            updated_user = dict(cur.fetchone())
        updated_user["trust_badge"] = get_user_trust_badge(updated_user["id"])
        return jsonify({"user": updated_user})

    @app.post("/api/listings")
    @auth_required
    def create_listing():
        payload = request.get_json(silent=True) or {}
        required = ["title", "description", "category", "item_condition", "price", "location"]
        missing = [field for field in required if payload.get(field) in (None, "")]
        if missing:
            return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

        try:
            price = float(payload["price"])
            if price <= 0:
                raise ValueError
        except ValueError:
            return jsonify({"error": "Price must be a positive number"}), 400

        with db_cursor(commit=True) as cur:
            listing_id = insert_and_get_id(
                cur,
                """
                INSERT INTO listings (seller_id, title, description, category, item_condition, price, location)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    g.current_user["id"],
                    payload["title"].strip(),
                    payload["description"].strip(),
                    payload["category"].strip(),
                    payload["item_condition"].strip(),
                    price,
                    payload["location"].strip(),
                ),
            )

        return jsonify({"listing_id": listing_id}), 201

    @app.post("/api/listings/<int:listing_id>/images")
    @auth_required
    def upload_listing_images(listing_id: int):
        if os.getenv("VERCEL") and not cloudinary_enabled:
            return (
                jsonify(
                    {
                        "error": (
                            "Image uploads require Cloudinary in this Vercel deployment. "
                            "Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
                        )
                    }
                ),
                501,
            )

        with db_cursor() as cur:
            cur.execute("SELECT seller_id FROM listings WHERE id = ?", (listing_id,))
            listing = cur.fetchone()

        if not listing:
            return jsonify({"error": "Listing not found"}), 404

        is_owner = listing["seller_id"] == g.current_user["id"]
        if not is_owner and not g.current_user["is_admin"]:
            return jsonify({"error": "Not allowed"}), 403

        files = request.files.getlist("images")
        if not files:
            return jsonify({"error": "No images uploaded"}), 400
        if len(files) > 8:
            return jsonify({"error": "Maximum of 8 images allowed"}), 400

        valid_files = [image for image in files if image.filename]
        if not valid_files:
            return jsonify({"error": "No valid images uploaded"}), 400

        for image in valid_files:
            if not is_allowed_image(image.filename, image.mimetype or ""):
                return (
                    jsonify(
                        {"error": "Invalid image type. Allowed: png, jpg, jpeg, webp, gif"}
                    ),
                    400,
                )

        uploaded_urls: list[str] = []
        with db_cursor(commit=True) as cur:
            for image in valid_files:
                try:
                    image_url = upload_image(image)
                except RuntimeError as exc:
                    return jsonify({"error": str(exc)}), 502
                cur.execute(
                    "INSERT INTO listing_images (listing_id, image_url) VALUES (?, ?)",
                    (listing_id, image_url),
                )
                uploaded_urls.append(image_url)

        return jsonify({"uploaded": uploaded_urls}), 201

    @app.get("/api/listings")
    def list_listings():
        filters = ["l.status = 'active'"]
        args: list[object] = []

        search = request.args.get("search", "").strip()
        category = request.args.get("category", "").strip()
        min_price = request.args.get("min_price")
        max_price = request.args.get("max_price")

        if search:
            filters.append("(l.title LIKE ? OR l.description LIKE ?)")
            q = f"%{search}%"
            args.extend([q, q])

        if category:
            filters.append("l.category = ?")
            args.append(category)

        if min_price:
            try:
                min_price_value = float(min_price)
            except ValueError:
                return jsonify({"error": "min_price must be a number"}), 400
            filters.append("l.price >= ?")
            args.append(min_price_value)

        if max_price:
            try:
                max_price_value = float(max_price)
            except ValueError:
                return jsonify({"error": "max_price must be a number"}), 400
            filters.append("l.price <= ?")
            args.append(max_price_value)

        query = f"""
            SELECT l.id, l.title, l.description, l.category, l.item_condition,
                   l.price, l.location, l.status, l.created_at,
                   u.id AS seller_id, u.full_name AS seller_name, u.department, u.avatar_url,
                   (
                       SELECT li.image_url
                       FROM listing_images li
                       WHERE li.listing_id = l.id
                       ORDER BY li.id ASC
                       LIMIT 1
                   ) AS thumbnail_url
            FROM listings l
            JOIN users u ON u.id = l.seller_id
            WHERE {' AND '.join(filters)}
            ORDER BY l.created_at DESC
        """

        with db_cursor() as cur:
            cur.execute(query, tuple(args))
            rows = [dict(row) for row in cur.fetchall()]

        for row in rows:
            row["seller_trust_badge"] = get_user_trust_badge(row["seller_id"])

        return jsonify({"listings": rows})

    @app.get("/api/listings/<int:listing_id>")
    def get_listing(listing_id: int):
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT l.*, u.full_name AS seller_name, u.email AS seller_email, u.department, u.level,
                       u.avatar_url, u.seller_bio
                FROM listings l
                JOIN users u ON u.id = l.seller_id
                WHERE l.id = ?
                """,
                (listing_id,),
            )
            row = cur.fetchone()

        if not row:
            return jsonify({"error": "Listing not found"}), 404

        listing_data = dict(row)
        listing_data["images"] = get_listing_images(listing_id)
        listing_data["seller_trust_badge"] = get_user_trust_badge(listing_data["seller_id"])
        return jsonify({"listing": listing_data})

    @app.put("/api/listings/<int:listing_id>")
    @auth_required
    def update_listing(listing_id: int):
        payload = request.get_json(silent=True) or {}

        with db_cursor() as cur:
            cur.execute("SELECT id, seller_id FROM listings WHERE id = ?", (listing_id,))
            listing = cur.fetchone()

        if not listing:
            return jsonify({"error": "Listing not found"}), 404

        is_owner = listing["seller_id"] == g.current_user["id"]
        if not is_owner and not g.current_user["is_admin"]:
            return jsonify({"error": "Not allowed"}), 403

        allowed = ["title", "description", "category", "item_condition", "price", "location", "status"]
        updates = {k: v for k, v in payload.items() if k in allowed}
        if not updates:
            return jsonify({"error": "No valid fields to update"}), 400

        if "price" in updates:
            try:
                updates["price"] = float(updates["price"])
                if updates["price"] <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return jsonify({"error": "Price must be a positive number"}), 400

        fields = ", ".join([f"{k} = ?" for k in updates.keys()])
        args = list(updates.values()) + [listing_id]

        with db_cursor(commit=True) as cur:
            cur.execute(f"UPDATE listings SET {fields} WHERE id = ?", tuple(args))

        return jsonify({"ok": True})

    @app.patch("/api/listings/<int:listing_id>/status")
    @auth_required
    def update_listing_status(listing_id: int):
        payload = request.get_json(silent=True) or {}
        status = payload.get("status", "").strip().lower()
        allowed_statuses = {"active", "reserved", "sold", "archived"}
        if status not in allowed_statuses:
            return jsonify({"error": "Invalid status"}), 400

        with db_cursor() as cur:
            cur.execute("SELECT seller_id FROM listings WHERE id = ?", (listing_id,))
            listing = cur.fetchone()

        if not listing:
            return jsonify({"error": "Listing not found"}), 404

        is_owner = listing["seller_id"] == g.current_user["id"]
        if not is_owner and not g.current_user["is_admin"]:
            return jsonify({"error": "Not allowed"}), 403

        with db_cursor(commit=True) as cur:
            cur.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))

        return jsonify({"ok": True, "status": status})

    @app.post("/api/favorites/<int:listing_id>")
    @auth_required
    def add_favorite(listing_id: int):
        with db_cursor(commit=True) as cur:
            cur.execute("SELECT id FROM listings WHERE id = ?", (listing_id,))
            if not cur.fetchone():
                return jsonify({"error": "Listing not found"}), 404

            if postgres_backend:
                cur.execute(
                    """
                    INSERT INTO favorites (user_id, listing_id)
                    VALUES (?, ?)
                    ON CONFLICT (user_id, listing_id) DO NOTHING
                    """,
                    (g.current_user["id"], listing_id),
                )
            else:
                cur.execute(
                    "INSERT OR IGNORE INTO favorites (user_id, listing_id) VALUES (?, ?)",
                    (g.current_user["id"], listing_id),
                )

        return jsonify({"ok": True})

    @app.delete("/api/favorites/<int:listing_id>")
    @auth_required
    def remove_favorite(listing_id: int):
        with db_cursor(commit=True) as cur:
            cur.execute(
                "DELETE FROM favorites WHERE user_id = ? AND listing_id = ?",
                (g.current_user["id"], listing_id),
            )

        return jsonify({"ok": True})

    @app.get("/api/favorites")
    @auth_required
    def list_favorites():
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT l.id, l.title, l.price, l.category, l.item_condition, l.location, l.status,
                       l.created_at, u.full_name AS seller_name
                FROM favorites f
                JOIN listings l ON l.id = f.listing_id
                JOIN users u ON u.id = l.seller_id
                WHERE f.user_id = ?
                ORDER BY f.created_at DESC
                """,
                (g.current_user["id"],),
            )
            rows = [dict(row) for row in cur.fetchall()]

        return jsonify({"favorites": rows})

    @app.post("/api/offers")
    @auth_required
    def create_offer():
        payload = request.get_json(silent=True) or {}
        listing_id = payload.get("listing_id")
        offered_price = payload.get("offered_price")
        message = str(payload.get("message", "")).strip()

        try:
            listing_id = int(listing_id)
        except (TypeError, ValueError):
            return jsonify({"error": "listing_id must be an integer"}), 400

        try:
            offered_price = float(offered_price)
            if offered_price <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "offered_price must be a positive number"}), 400

        if len(message) > 500:
            return jsonify({"error": "message must be 500 characters or less"}), 400

        with db_cursor(commit=True) as cur:
            cur.execute(
                "SELECT id, seller_id, status, title FROM listings WHERE id = ?",
                (listing_id,),
            )
            listing = cur.fetchone()

            if not listing:
                return jsonify({"error": "Listing not found"}), 404
            if listing["status"] != "active":
                return jsonify({"error": "Listing is not active"}), 400

            seller_id = listing["seller_id"]
            buyer_id = g.current_user["id"]
            if buyer_id == seller_id:
                return jsonify({"error": "You cannot make an offer on your own listing"}), 400

            cur.execute(
                """
                SELECT id FROM offers
                WHERE listing_id = ? AND buyer_id = ? AND status IN ('pending', 'accepted')
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (listing_id, buyer_id),
            )
            existing = cur.fetchone()
            if existing:
                return jsonify({"error": "You already have an active offer for this listing"}), 409

            offer_id = insert_and_get_id(
                cur,
                """
                INSERT INTO offers (listing_id, buyer_id, seller_id, created_by, offered_price, message)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (listing_id, buyer_id, seller_id, buyer_id, offered_price, message),
            )

        create_notification(
            user_id=seller_id,
            notif_type="new_offer",
            title="New Offer Received",
            body=f"{g.current_user['full_name']} offered {offered_price:.0f} on {listing['title']}.",
            entity_type="offer",
            entity_id=offer_id,
        )

        return jsonify({"offer_id": offer_id, "status": "pending"}), 201

    @app.get("/api/offers")
    @auth_required
    def list_offers():
        user_id = g.current_user["id"]
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT o.id, o.listing_id, o.buyer_id, o.seller_id, o.created_by, o.parent_offer_id,
                       o.accepted_by, o.offered_price, o.message, o.status, o.created_at, o.updated_at,
                       l.title AS listing_title, l.price AS listing_price, l.status AS listing_status,
                       l.category, l.location,
                       buyer.full_name AS buyer_name,
                       seller.full_name AS seller_name
                FROM offers o
                JOIN listings l ON l.id = o.listing_id
                JOIN users buyer ON buyer.id = o.buyer_id
                JOIN users seller ON seller.id = o.seller_id
                WHERE o.buyer_id = ? OR o.seller_id = ?
                ORDER BY o.created_at DESC
                """,
                (user_id, user_id),
            )
            rows = [dict(row) for row in cur.fetchall()]

        for row in rows:
            row["role"] = "buyer" if row["buyer_id"] == user_id else "seller"

        return jsonify({"offers": rows})

    @app.post("/api/offers/<int:offer_id>/counter")
    @auth_required
    def counter_offer(offer_id: int):
        payload = request.get_json(silent=True) or {}
        offered_price = payload.get("offered_price")
        message = str(payload.get("message", "")).strip()

        try:
            offered_price = float(offered_price)
            if offered_price <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "offered_price must be a positive number"}), 400

        if len(message) > 500:
            return jsonify({"error": "message must be 500 characters or less"}), 400

        user_id = g.current_user["id"]
        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                SELECT o.id, o.listing_id, o.buyer_id, o.seller_id, o.created_by, o.status,
                       l.status AS listing_status, l.title
                FROM offers o
                JOIN listings l ON l.id = o.listing_id
                WHERE o.id = ?
                """,
                (offer_id,),
            )
            offer = cur.fetchone()

            if not offer:
                return jsonify({"error": "Offer not found"}), 404
            if offer["status"] != "pending":
                return jsonify({"error": "Only pending offers can be countered"}), 400
            if offer["listing_status"] != "active":
                return jsonify({"error": "Listing is not active"}), 400
            if user_id == offer["created_by"]:
                return jsonify({"error": "You cannot counter your own offer"}), 403

            cur.execute(
                "UPDATE offers SET status = 'countered', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (offer_id,),
            )

            new_offer_id = insert_and_get_id(
                cur,
                """
                INSERT INTO offers (listing_id, buyer_id, seller_id, created_by, parent_offer_id, offered_price, message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    offer["listing_id"],
                    offer["buyer_id"],
                    offer["seller_id"],
                    user_id,
                    offer_id,
                    offered_price,
                    message,
                ),
            )

        receiver_id = offer["buyer_id"] if user_id == offer["seller_id"] else offer["seller_id"]
        create_notification(
            user_id=receiver_id,
            notif_type="counter_offer",
            title="New Counter Offer",
            body=f"{g.current_user['full_name']} sent a counter offer on {offer['title']}.",
            entity_type="offer",
            entity_id=new_offer_id,
        )

        return jsonify({"offer_id": new_offer_id, "status": "pending"}), 201

    @app.patch("/api/offers/<int:offer_id>/status")
    @auth_required
    def update_offer_status(offer_id: int):
        payload = request.get_json(silent=True) or {}
        status = str(payload.get("status", "")).strip().lower()
        allowed_statuses = {"accepted", "rejected", "canceled"}
        if status not in allowed_statuses:
            return jsonify({"error": "Invalid status"}), 400

        user_id = g.current_user["id"]
        auto_completed = False
        transaction_id = None
        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                SELECT o.id, o.buyer_id, o.seller_id, o.created_by, o.accepted_by,
                       o.status, o.listing_id, o.offered_price,
                       l.title, l.status AS listing_status
                FROM offers o
                JOIN listings l ON l.id = o.listing_id
                WHERE o.id = ?
                """,
                (offer_id,),
            )
            offer = cur.fetchone()

            if not offer:
                return jsonify({"error": "Offer not found"}), 404
            if offer["status"] not in {"pending", "accepted"}:
                return jsonify({"error": "Offer can no longer be updated"}), 400

            is_buyer = user_id == offer["buyer_id"]
            is_seller = user_id == offer["seller_id"]
            is_creator = user_id == offer["created_by"]
            if offer["status"] != "pending" and status in {"accepted", "rejected"}:
                return jsonify({"error": "Only pending offers can be accepted or rejected"}), 400
            if status in {"accepted", "rejected"} and is_creator and not g.current_user["is_admin"]:
                return jsonify({"error": "Only the receiver can accept or reject"}), 403
            if status == "canceled":
                can_cancel = is_creator
                if (
                    offer["status"] == "accepted"
                    and offer["accepted_by"] == offer["seller_id"]
                    and is_buyer
                ):
                    can_cancel = True
                if not can_cancel and not g.current_user["is_admin"]:
                    return jsonify({"error": "Only the sender can cancel"}), 403
            if status == "accepted" and offer["listing_status"] != "active":
                return jsonify({"error": "Listing is not active"}), 400

            if status == "accepted":
                cur.execute(
                    """
                    UPDATE offers
                    SET status = ?, accepted_by = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (status, user_id, offer_id),
                )

                if user_id == offer["seller_id"]:
                    cur.execute(
                        "UPDATE listings SET status = 'reserved' WHERE id = ?",
                        (offer["listing_id"],),
                    )
                    cur.execute(
                        """
                        UPDATE offers
                        SET status = 'rejected', updated_at = CURRENT_TIMESTAMP
                        WHERE listing_id = ? AND id != ? AND status = 'pending'
                        """,
                        (offer["listing_id"], offer_id),
                    )
                else:
                    transaction_id = finalize_transaction(cur, offer, completed_by=user_id)
                    auto_completed = True
            else:
                cur.execute(
                    "UPDATE offers SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (status, offer_id),
                )
                if status == "canceled" and offer["status"] == "accepted":
                    cur.execute(
                        "UPDATE listings SET status = 'active' WHERE id = ?",
                        (offer["listing_id"],),
                    )

        if auto_completed:
            create_notification(
                user_id=offer["seller_id"],
                notif_type="sale_completed",
                title="Sale Completed",
                body=f"{g.current_user['full_name']} accepted your offer on {offer['title']}.",
                entity_type="transaction",
                entity_id=transaction_id,
            )
            create_notification(
                user_id=offer["buyer_id"],
                notif_type="sale_completed",
                title="Purchase Confirmed",
                body=f"You accepted the offer and {offer['title']} is marked as sold.",
                entity_type="transaction",
                entity_id=transaction_id,
            )
            return jsonify({"ok": True, "status": "completed", "transaction_id": transaction_id})

        if status == "accepted":
            create_notification(
                user_id=offer["buyer_id"],
                notif_type="offer_accepted",
                title="Offer Accepted",
                body=f"Your offer on {offer['title']} was accepted. Please confirm to complete the sale.",
                entity_type="offer",
                entity_id=offer_id,
            )
            create_notification(
                user_id=offer["seller_id"],
                notif_type="offer_update",
                title="Offer Accepted",
                body=f"You accepted the offer on {offer['title']}. Waiting for buyer confirmation.",
                entity_type="offer",
                entity_id=offer_id,
            )
        elif status == "rejected":
            create_notification(
                user_id=offer["buyer_id"] if offer["created_by"] == offer["buyer_id"] else offer["seller_id"],
                notif_type="offer_rejected",
                title="Offer Rejected",
                body=f"Your offer on {offer['title']} was rejected.",
                entity_type="offer",
                entity_id=offer_id,
            )
        elif status == "canceled":
            create_notification(
                user_id=offer["seller_id"] if offer["created_by"] == offer["buyer_id"] else offer["buyer_id"],
                notif_type="offer_canceled",
                title="Offer Canceled",
                body=f"The offer on {offer['title']} was canceled.",
                entity_type="offer",
                entity_id=offer_id,
            )

        return jsonify({"ok": True, "status": status})

    @app.post("/api/transactions")
    @auth_required
    def create_transaction():
        payload = request.get_json(silent=True) or {}
        offer_id = payload.get("offer_id")

        try:
            offer_id = int(offer_id)
        except (TypeError, ValueError):
            return jsonify({"error": "offer_id must be an integer"}), 400

        user_id = g.current_user["id"]
        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                SELECT o.id, o.listing_id, o.buyer_id, o.seller_id, o.offered_price, o.status,
                       o.accepted_by, o.created_by,
                       l.status AS listing_status, l.title
                FROM offers o
                JOIN listings l ON l.id = o.listing_id
                WHERE o.id = ?
                """,
                (offer_id,),
            )
            offer = cur.fetchone()
            if not offer:
                return jsonify({"error": "Offer not found"}), 404

            if user_id != offer["buyer_id"] and not g.current_user["is_admin"]:
                return jsonify({"error": "Only the buyer can confirm this sale"}), 403

            if offer["status"] != "accepted":
                return jsonify({"error": "Offer must be accepted before confirmation"}), 400
            if offer["accepted_by"] != offer["seller_id"]:
                return jsonify({"error": "This offer does not require buyer confirmation"}), 400
            if offer["listing_status"] != "reserved":
                return jsonify({"error": "Listing is not reserved"}), 400

            cur.execute("SELECT id FROM transactions WHERE offer_id = ?", (offer_id,))
            existing = cur.fetchone()
            if existing:
                return jsonify({"transaction_id": existing["id"], "existing": True})

            transaction_id = finalize_transaction(cur, offer, completed_by=user_id)

        create_notification(
            user_id=offer["seller_id"],
            notif_type="sale_completed",
            title="Sale Completed",
            body=f"The buyer confirmed the purchase of {offer['title']}.",
            entity_type="transaction",
            entity_id=transaction_id,
        )
        create_notification(
            user_id=offer["buyer_id"],
            notif_type="sale_completed",
            title="Purchase Confirmed",
            body=f"You confirmed the purchase of {offer['title']}.",
            entity_type="transaction",
            entity_id=transaction_id,
        )

        return jsonify({"transaction_id": transaction_id, "status": "completed"}), 201

    @app.get("/api/transactions")
    @auth_required
    def list_transactions():
        user_id = g.current_user["id"]
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.listing_id, t.buyer_id, t.seller_id, t.offer_id, t.final_price,
                       t.status, t.completed_by, t.created_at, t.completed_at,
                       l.title AS listing_title, l.category, l.location,
                       buyer.full_name AS buyer_name,
                       seller.full_name AS seller_name
                FROM transactions t
                JOIN listings l ON l.id = t.listing_id
                JOIN users buyer ON buyer.id = t.buyer_id
                JOIN users seller ON seller.id = t.seller_id
                WHERE t.buyer_id = ? OR t.seller_id = ?
                ORDER BY t.created_at DESC
                """,
                (user_id, user_id),
            )
            rows = [dict(row) for row in cur.fetchall()]

        for row in rows:
            row["role"] = "buyer" if row["buyer_id"] == user_id else "seller"

        return jsonify({"transactions": rows})

    @app.get("/api/notifications")
    @auth_required
    def list_notifications():
        user_id = g.current_user["id"]
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT id, notif_type, title, body, entity_type, entity_id, is_read, created_at
                FROM notifications
                WHERE user_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (user_id,),
            )
            notifications = [dict(row) for row in cur.fetchall()]

            cur.execute(
                "SELECT COUNT(*) AS count FROM notifications WHERE user_id = ? AND is_read = 0",
                (user_id,),
            )
            unread_count = cur.fetchone()["count"]

        return jsonify({"notifications": notifications, "unread_count": unread_count})

    @app.patch("/api/notifications/<int:notification_id>/read")
    @auth_required
    def mark_notification_read(notification_id: int):
        user_id = g.current_user["id"]
        with db_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                (notification_id, user_id),
            )
            if cur.rowcount == 0:
                return jsonify({"error": "Notification not found"}), 404

        return jsonify({"ok": True})

    @app.patch("/api/notifications/read-all")
    @auth_required
    def mark_all_notifications_read():
        user_id = g.current_user["id"]
        with db_cursor(commit=True) as cur:
            cur.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
        return jsonify({"ok": True})

    @app.post("/api/chats")
    @auth_required
    def create_chat():
        payload = request.get_json(silent=True) or {}
        listing_id = payload.get("listing_id")
        seller_id = payload.get("seller_id")

        if not seller_id:
            return jsonify({"error": "seller_id is required"}), 400

        buyer_id = g.current_user["id"]
        if buyer_id == seller_id:
            return jsonify({"error": "Cannot chat with yourself"}), 400

        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                SELECT id FROM chats
                WHERE buyer_id = ? AND seller_id = ? AND (listing_id = ? OR (? IS NULL AND listing_id IS NULL))
                """,
                (buyer_id, seller_id, listing_id, listing_id),
            )
            existing = cur.fetchone()
            if existing:
                return jsonify({"chat_id": existing["id"], "existing": True})

            chat_id = insert_and_get_id(
                cur,
                "INSERT INTO chats (listing_id, buyer_id, seller_id) VALUES (?, ?, ?)",
                (listing_id, buyer_id, seller_id),
            )

        create_notification(
            user_id=seller_id,
            notif_type="chat_started",
            title="New Chat Started",
            body=f"{g.current_user['full_name']} started a conversation with you.",
            entity_type="chat",
            entity_id=chat_id,
        )

        return jsonify({"chat_id": chat_id, "existing": False}), 201

    @app.get("/api/chats")
    @auth_required
    def list_chats():
        user_id = g.current_user["id"]
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT c.id, c.listing_id, c.buyer_id, c.seller_id, c.created_at,
                       CASE WHEN c.buyer_id = ? THEN seller.full_name ELSE buyer.full_name END AS other_user_name,
                       l.title AS listing_title,
                       (
                           SELECT m.body FROM messages m
                           WHERE m.chat_id = c.id
                           ORDER BY m.created_at DESC
                           LIMIT 1
                       ) AS last_message
                FROM chats c
                JOIN users buyer ON buyer.id = c.buyer_id
                JOIN users seller ON seller.id = c.seller_id
                LEFT JOIN listings l ON l.id = c.listing_id
                WHERE c.buyer_id = ? OR c.seller_id = ?
                ORDER BY c.created_at DESC
                """,
                (user_id, user_id, user_id),
            )
            rows = [dict(row) for row in cur.fetchall()]

        return jsonify({"chats": rows})

    @app.get("/api/chats/<int:chat_id>/messages")
    @auth_required
    def list_messages(chat_id: int):
        user_id = g.current_user["id"]
        with db_cursor() as cur:
            cur.execute("SELECT buyer_id, seller_id FROM chats WHERE id = ?", (chat_id,))
            chat = cur.fetchone()
            if not chat:
                return jsonify({"error": "Chat not found"}), 404
            if user_id not in (chat["buyer_id"], chat["seller_id"]):
                return jsonify({"error": "Not allowed"}), 403

            cur.execute(
                """
                SELECT m.id, m.chat_id, m.sender_id, m.body, m.created_at, u.full_name AS sender_name
                FROM messages m
                JOIN users u ON u.id = m.sender_id
                WHERE m.chat_id = ?
                ORDER BY m.created_at ASC
                """,
                (chat_id,),
            )
            rows = [dict(row) for row in cur.fetchall()]

        return jsonify({"messages": rows})

    @app.post("/api/chats/<int:chat_id>/messages")
    @auth_required
    def send_message(chat_id: int):
        payload = request.get_json(silent=True) or {}
        body = payload.get("body", "").strip()
        if not body:
            return jsonify({"error": "Message body is required"}), 400

        user_id = g.current_user["id"]
        with db_cursor(commit=True) as cur:
            cur.execute("SELECT buyer_id, seller_id FROM chats WHERE id = ?", (chat_id,))
            chat = cur.fetchone()
            if not chat:
                return jsonify({"error": "Chat not found"}), 404
            if user_id not in (chat["buyer_id"], chat["seller_id"]):
                return jsonify({"error": "Not allowed"}), 403

            message_id = insert_and_get_id(
                cur,
                "INSERT INTO messages (chat_id, sender_id, body) VALUES (?, ?, ?)",
                (chat_id, user_id, body),
            )

        recipient_id = chat["seller_id"] if user_id == chat["buyer_id"] else chat["buyer_id"]
        create_notification(
            user_id=recipient_id,
            notif_type="new_message",
            title="New Message",
            body=f"{g.current_user['full_name']} sent you a message.",
            entity_type="chat",
            entity_id=chat_id,
        )

        return jsonify({"message_id": message_id}), 201

    @app.post("/api/reports")
    @auth_required
    def create_report():
        payload = request.get_json(silent=True) or {}
        target_type = payload.get("target_type", "").strip().lower()
        target_id = payload.get("target_id")
        reason = payload.get("reason", "").strip()

        if target_type not in {"user", "listing", "message"}:
            return jsonify({"error": "Invalid target_type"}), 400
        if not isinstance(target_id, int):
            return jsonify({"error": "target_id must be an integer"}), 400
        if len(reason) < 5:
            return jsonify({"error": "Reason must be at least 5 characters"}), 400

        with db_cursor(commit=True) as cur:
            report_id = insert_and_get_id(
                cur,
                "INSERT INTO reports (reporter_id, target_type, target_id, reason) VALUES (?, ?, ?, ?)",
                (g.current_user["id"], target_type, target_id, reason),
            )

            cur.execute("SELECT id FROM users WHERE is_admin = 1")
            admin_ids = [row["id"] for row in cur.fetchall()]

        for admin_id in admin_ids:
            create_notification(
                user_id=admin_id,
                notif_type="new_report",
                title="New Report Submitted",
                body=f"A new {target_type} report needs review.",
                entity_type="report",
                entity_id=report_id,
            )

        return jsonify({"report_id": report_id}), 201

    @app.get("/api/admin/reports")
    @admin_required
    def admin_reports():
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT r.id, r.target_type, r.target_id, r.reason, r.status, r.created_at,
                       u.full_name AS reporter_name
                FROM reports r
                JOIN users u ON u.id = r.reporter_id
                ORDER BY r.created_at DESC
                """
            )
            rows = [dict(row) for row in cur.fetchall()]
        return jsonify({"reports": rows})

    @app.get("/api/admin/offers")
    @admin_required
    def admin_offers():
        status = request.args.get("status", "").strip().lower()
        filters = []
        args: list[object] = []
        if status:
            filters.append("o.status = ?")
            args.append(status)

        where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
        with db_cursor() as cur:
            cur.execute(
                f"""
                SELECT o.id, o.listing_id, o.buyer_id, o.seller_id, o.created_by, o.parent_offer_id,
                       o.accepted_by, o.offered_price, o.message, o.status, o.created_at,
                       l.title AS listing_title,
                       buyer.full_name AS buyer_name,
                       seller.full_name AS seller_name
                FROM offers o
                JOIN listings l ON l.id = o.listing_id
                JOIN users buyer ON buyer.id = o.buyer_id
                JOIN users seller ON seller.id = o.seller_id
                {where_clause}
                ORDER BY o.created_at DESC
                """
            ,
                tuple(args),
            )
            rows = [dict(row) for row in cur.fetchall()]

        return jsonify({"offers": rows})

    @app.get("/api/admin/transactions")
    @admin_required
    def admin_transactions():
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.listing_id, t.buyer_id, t.seller_id, t.offer_id, t.final_price,
                       t.status, t.completed_by, t.created_at, t.completed_at,
                       l.title AS listing_title,
                       buyer.full_name AS buyer_name,
                       seller.full_name AS seller_name
                FROM transactions t
                JOIN listings l ON l.id = t.listing_id
                JOIN users buyer ON buyer.id = t.buyer_id
                JOIN users seller ON seller.id = t.seller_id
                ORDER BY t.created_at DESC
                """
            )
            rows = [dict(row) for row in cur.fetchall()]

        return jsonify({"transactions": rows})

    @app.patch("/api/admin/reports/<int:report_id>")
    @admin_required
    def admin_update_report(report_id: int):
        payload = request.get_json(silent=True) or {}
        status = payload.get("status", "").strip().lower()
        if status not in {"open", "resolved"}:
            return jsonify({"error": "Invalid status"}), 400

        with db_cursor(commit=True) as cur:
            cur.execute("SELECT reporter_id FROM reports WHERE id = ?", (report_id,))
            report_row = cur.fetchone()
            if not report_row:
                return jsonify({"error": "Report not found"}), 404

            cur.execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))

        create_notification(
            user_id=report_row["reporter_id"],
            notif_type="report_update",
            title="Report Status Updated",
            body=f"Your report #{report_id} is now '{status}'.",
            entity_type="report",
            entity_id=report_id,
        )

        return jsonify({"ok": True, "status": status})

    @app.patch("/api/admin/listings/<int:listing_id>/status")
    @admin_required
    def admin_listing_status(listing_id: int):
        payload = request.get_json(silent=True) or {}
        status = payload.get("status", "").strip().lower()
        if status not in {"active", "reserved", "sold", "archived"}:
            return jsonify({"error": "Invalid status"}), 400

        with db_cursor(commit=True) as cur:
            cur.execute("SELECT seller_id FROM listings WHERE id = ?", (listing_id,))
            listing_row = cur.fetchone()
            if not listing_row:
                return jsonify({"error": "Listing not found"}), 404

            cur.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))

        create_notification(
            user_id=listing_row["seller_id"],
            notif_type="listing_status",
            title="Listing Status Updated",
            body=f"Your listing #{listing_id} status is now '{status}'.",
            entity_type="listing",
            entity_id=listing_id,
        )

        return jsonify({"ok": True, "status": status})

    @app.get("/api/admin/metrics")
    @admin_required
    def admin_metrics():
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) as count FROM users")
            users = cur.fetchone()["count"]

            cur.execute("SELECT COUNT(*) as count FROM listings")
            listings = cur.fetchone()["count"]

            cur.execute("SELECT COUNT(*) as count FROM chats")
            chats = cur.fetchone()["count"]

            cur.execute("SELECT COUNT(*) as count FROM reports WHERE status = 'open'")
            open_reports = cur.fetchone()["count"]

        return jsonify(
            {
                "metrics": {
                    "users": users,
                    "listings": listings,
                    "chats": chats,
                    "open_reports": open_reports,
                }
            }
        )

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Route not found"}), 404

    @app.errorhandler(500)
    def server_error(error):
        return jsonify({"error": "Internal server error", "detail": str(error)}), 500

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5050"))
    app.run(debug=True, port=port)
