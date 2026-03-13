import os
from functools import wraps
from typing import Any, Callable

import jwt
from flask import g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from backend.db import db_cursor

JWT_SECRET = os.getenv("BAZEHUB_JWT_SECRET", "change-this-secret")
JWT_ALG = "HS256"


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, password)


def create_token(user_id: int, email: str) -> str:
    payload = {"user_id": user_id, "email": email}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])


def auth_required(fn: Callable):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing bearer token"}), 401

        token = auth_header.split(" ", 1)[1]
        try:
            payload = decode_token(token)
        except jwt.PyJWTError:
            return jsonify({"error": "Invalid token"}), 401

        user_id = payload.get("user_id")
        if not user_id:
            return jsonify({"error": "Invalid token payload"}), 401

        with db_cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name, email, department, level, avatar_url, seller_bio, is_admin
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            )
            row = cur.fetchone()

        if not row:
            return jsonify({"error": "User not found"}), 401

        g.current_user = dict(row)
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable):
    @wraps(fn)
    @auth_required
    def wrapper(*args, **kwargs):
        if not g.current_user.get("is_admin"):
            return jsonify({"error": "Admin access required"}), 403
        return fn(*args, **kwargs)

    return wrapper
