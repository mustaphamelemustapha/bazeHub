from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from flask import Flask, g, jsonify, render_template, request
from werkzeug.utils import secure_filename

from backend.auth import admin_required, auth_required, create_token, hash_password, verify_password
from backend.db import db_cursor, init_db


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static",
        static_url_path="/static",
    )

    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

    init_db()
    uploads_dir = os.path.join(app.static_folder, "uploads")
    os.makedirs(uploads_dir, exist_ok=True)
    app.config["UPLOADS_DIR"] = uploads_dir

    allowed_image_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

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
                cur.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash, department, level)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        payload["full_name"].strip(),
                        email,
                        hash_password(payload["password"]),
                        payload.get("department", "").strip(),
                        payload.get("level", "").strip(),
                    ),
                )
                user_id = cur.lastrowid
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
        return jsonify({"user": g.current_user})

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
            cur.execute(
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
            listing_id = cur.lastrowid

        return jsonify({"listing_id": listing_id}), 201

    @app.post("/api/listings/<int:listing_id>/images")
    @auth_required
    def upload_listing_images(listing_id: int):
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
                suffix = Path(secure_filename(image.filename)).suffix.lower()
                filename = f"{uuid4().hex}{suffix}"
                target_path = os.path.join(app.config["UPLOADS_DIR"], filename)
                image.save(target_path)

                image_url = f"/static/uploads/{filename}"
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
                   u.id AS seller_id, u.full_name AS seller_name, u.department,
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

        return jsonify({"listings": rows})

    @app.get("/api/listings/<int:listing_id>")
    def get_listing(listing_id: int):
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT l.*, u.full_name AS seller_name, u.email AS seller_email, u.department, u.level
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
        allowed_statuses = {"active", "sold", "archived"}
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

            cur.execute(
                "INSERT INTO chats (listing_id, buyer_id, seller_id) VALUES (?, ?, ?)",
                (listing_id, buyer_id, seller_id),
            )
            chat_id = cur.lastrowid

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

            cur.execute(
                "INSERT INTO messages (chat_id, sender_id, body) VALUES (?, ?, ?)",
                (chat_id, user_id, body),
            )
            message_id = cur.lastrowid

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
            cur.execute(
                "INSERT INTO reports (reporter_id, target_type, target_id, reason) VALUES (?, ?, ?, ?)",
                (g.current_user["id"], target_type, target_id, reason),
            )
            report_id = cur.lastrowid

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

    @app.patch("/api/admin/reports/<int:report_id>")
    @admin_required
    def admin_update_report(report_id: int):
        payload = request.get_json(silent=True) or {}
        status = payload.get("status", "").strip().lower()
        if status not in {"open", "resolved"}:
            return jsonify({"error": "Invalid status"}), 400

        with db_cursor(commit=True) as cur:
            cur.execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))
            if cur.rowcount == 0:
                return jsonify({"error": "Report not found"}), 404

        return jsonify({"ok": True, "status": status})

    @app.patch("/api/admin/listings/<int:listing_id>/status")
    @admin_required
    def admin_listing_status(listing_id: int):
        payload = request.get_json(silent=True) or {}
        status = payload.get("status", "").strip().lower()
        if status not in {"active", "sold", "archived"}:
            return jsonify({"error": "Invalid status"}), 400

        with db_cursor(commit=True) as cur:
            cur.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))
            if cur.rowcount == 0:
                return jsonify({"error": "Listing not found"}), 404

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
