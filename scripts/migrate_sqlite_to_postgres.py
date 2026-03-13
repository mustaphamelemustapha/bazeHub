#!/usr/bin/env python3
"""One-time migration tool: SQLite -> PostgreSQL.

Usage examples:
  python3.11 scripts/migrate_sqlite_to_postgres.py --sqlite-path backend/bazehub.db --dry-run
  python3.11 scripts/migrate_sqlite_to_postgres.py --sqlite-path backend/bazehub.db --clear-target

PostgreSQL URL is read from --postgres-url or DATABASE_URL / POSTGRES_URL.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

# Ensure project root import works when running script directly.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.db import init_db  # noqa: E402


TABLE_DEFS: list[tuple[str, list[str], str | None]] = [
    (
        "users",
        [
            "id",
            "full_name",
            "email",
            "password_hash",
            "department",
            "level",
            "avatar_url",
            "seller_bio",
            "is_admin",
            "created_at",
        ],
        "(id)",
    ),
    (
        "listings",
        [
            "id",
            "seller_id",
            "title",
            "description",
            "category",
            "item_condition",
            "price",
            "location",
            "status",
            "created_at",
        ],
        "(id)",
    ),
    (
        "favorites",
        ["user_id", "listing_id", "created_at"],
        "(user_id, listing_id)",
    ),
    (
        "chats",
        ["id", "listing_id", "buyer_id", "seller_id", "created_at"],
        "(id)",
    ),
    (
        "messages",
        ["id", "chat_id", "sender_id", "body", "created_at"],
        "(id)",
    ),
    (
        "reports",
        [
            "id",
            "reporter_id",
            "target_type",
            "target_id",
            "reason",
            "status",
            "created_at",
        ],
        "(id)",
    ),
    (
        "listing_images",
        ["id", "listing_id", "image_url", "created_at"],
        "(id)",
    ),
    (
        "notifications",
        [
            "id",
            "user_id",
            "notif_type",
            "title",
            "body",
            "entity_type",
            "entity_id",
            "is_read",
            "created_at",
        ],
        "(id)",
    ),
]

SERIAL_TABLES = [
    "users",
    "listings",
    "chats",
    "messages",
    "reports",
    "listing_images",
    "notifications",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migrate BazeHub data from SQLite to PostgreSQL")
    parser.add_argument(
        "--sqlite-path",
        default=str(ROOT / "backend" / "bazehub.db"),
        help="Path to source SQLite file",
    )
    parser.add_argument(
        "--postgres-url",
        default="",
        help="PostgreSQL URL (fallback: DATABASE_URL / POSTGRES_URL)",
    )
    parser.add_argument(
        "--clear-target",
        action="store_true",
        help="Truncate target tables before import",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow import into a non-empty target without truncating",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print migration counts only, do not write to PostgreSQL",
    )
    return parser.parse_args()


def ensure_postgres_schema(pg_url: str) -> None:
    previous_database_url = os.environ.get("DATABASE_URL")
    previous_postgres_url = os.environ.get("POSTGRES_URL")
    try:
        os.environ["DATABASE_URL"] = pg_url
        init_db()
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url

        if previous_postgres_url is None:
            os.environ.pop("POSTGRES_URL", None)
        else:
            os.environ["POSTGRES_URL"] = previous_postgres_url


def fetch_sqlite_rows(conn: sqlite3.Connection, table: str, columns: list[str]) -> list[dict[str, Any]]:
    cur = conn.cursor()
    order = " ORDER BY id ASC" if "id" in columns else ""
    cur.execute(f"SELECT {', '.join(columns)} FROM {table}{order}")
    return [dict(row) for row in cur.fetchall()]


def table_count(pg_cur: Any, table: str) -> int:
    pg_cur.execute(f"SELECT COUNT(*) FROM {table}")
    return int(pg_cur.fetchone()[0])


def main() -> int:
    args = parse_args()

    sqlite_path = Path(args.sqlite_path).expanduser().resolve()
    if not sqlite_path.exists():
        print(f"[error] SQLite source not found: {sqlite_path}")
        return 1

    postgres_url = (
        args.postgres_url.strip()
        or os.getenv("DATABASE_URL", "").strip()
        or os.getenv("POSTGRES_URL", "").strip()
    )
    if not postgres_url:
        print("[error] PostgreSQL URL missing. Provide --postgres-url or set DATABASE_URL/POSTGRES_URL")
        return 1

    if not (postgres_url.startswith("postgresql://") or postgres_url.startswith("postgres://")):
        print("[error] Invalid PostgreSQL URL. Must start with postgresql:// or postgres://")
        return 1

    print(f"[info] SQLite source: {sqlite_path}")
    print("[info] Ensuring PostgreSQL schema exists...")
    ensure_postgres_schema(postgres_url)

    import psycopg

    sqlite_conn = sqlite3.connect(str(sqlite_path))
    sqlite_conn.row_factory = sqlite3.Row

    try:
        with psycopg.connect(postgres_url) as pg_conn:
            with pg_conn.cursor() as pg_cur:
                source_counts: dict[str, int] = {}
                for table, columns, _ in TABLE_DEFS:
                    rows = fetch_sqlite_rows(sqlite_conn, table, columns)
                    source_counts[table] = len(rows)

                print("[info] Source row counts:")
                for table, count in source_counts.items():
                    print(f"  - {table}: {count}")

                if args.dry_run:
                    print("[ok] Dry run completed. No changes written.")
                    return 0

                target_counts = {table: table_count(pg_cur, table) for table, _, _ in TABLE_DEFS}
                any_target_data = any(count > 0 for count in target_counts.values())

                if any_target_data and not args.clear_target and not args.force:
                    print("[error] Target DB has existing data. Use --clear-target or --force.")
                    print("[info] Target row counts:")
                    for table, count in target_counts.items():
                        print(f"  - {table}: {count}")
                    return 1

                if args.clear_target:
                    print("[info] Clearing target tables...")
                    pg_cur.execute(
                        "TRUNCATE TABLE notifications, listing_images, reports, messages, chats, favorites, listings, users RESTART IDENTITY CASCADE"
                    )

                for table, columns, conflict_target in TABLE_DEFS:
                    rows = fetch_sqlite_rows(sqlite_conn, table, columns)
                    if not rows:
                        continue

                    placeholders = ", ".join(["%s"] * len(columns))
                    col_list = ", ".join(columns)
                    sql = f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})"
                    if conflict_target:
                        sql += f" ON CONFLICT {conflict_target} DO NOTHING"

                    values = [tuple(row[col] for col in columns) for row in rows]
                    pg_cur.executemany(sql, values)
                    print(f"[ok] Imported {len(values)} row(s) into {table}")

                for table in SERIAL_TABLES:
                    pg_cur.execute(
                        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 0) + 1, false)"
                    )

            pg_conn.commit()

        print("[ok] Migration completed successfully.")
        return 0
    finally:
        sqlite_conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
