import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "").strip() or os.getenv("POSTGRES_URL", "").strip()


def is_postgres() -> bool:
    url = get_database_url().lower()
    return url.startswith("postgresql://") or url.startswith("postgres://")


def get_db_path() -> str:
    configured = os.getenv("BAZEHUB_DB_PATH")
    if configured:
        return configured

    # Vercel functions are read-only except /tmp.
    if os.getenv("VERCEL"):
        return "/tmp/bazehub.db"

    return os.path.join(os.path.dirname(__file__), "bazehub.db")


class CursorAdapter:
    def __init__(self, cursor: Any, postgres: bool):
        self._cursor = cursor
        self._postgres = postgres

    def _rewrite_sql(self, query: str) -> str:
        if not self._postgres:
            return query
        # Keep existing sqlite-style placeholders working on psycopg.
        return query.replace("?", "%s")

    def execute(self, query: str, params: tuple[Any, ...] | list[Any] = ()):
        self._cursor.execute(self._rewrite_sql(query), params)
        return self

    def executemany(self, query: str, param_seq: list[tuple[Any, ...]]):
        self._cursor.executemany(self._rewrite_sql(query), param_seq)
        return self

    def executescript(self, script: str):
        statements = [stmt.strip() for stmt in script.split(";") if stmt.strip()]
        for statement in statements:
            self.execute(statement)
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    @property
    def lastrowid(self):
        return getattr(self._cursor, "lastrowid", None)


def get_connection():
    if is_postgres():
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(get_database_url(), row_factory=dict_row)

    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_cursor(commit: bool = False) -> Iterator[CursorAdapter]:
    conn = get_connection()
    postgres_backend = is_postgres()
    try:
        cur = CursorAdapter(conn.cursor(), postgres=postgres_backend)
        yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    if is_postgres():
        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id BIGSERIAL PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    department TEXT,
                    level TEXT,
                    avatar_url TEXT,
                    seller_bio TEXT,
                    is_admin INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS listings (
                    id BIGSERIAL PRIMARY KEY,
                    seller_id BIGINT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    item_condition TEXT NOT NULL,
                    price DOUBLE PRECISION NOT NULL,
                    location TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS favorites (
                    user_id BIGINT NOT NULL,
                    listing_id BIGINT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, listing_id),
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chats (
                    id BIGSERIAL PRIMARY KEY,
                    listing_id BIGINT,
                    buyer_id BIGINT NOT NULL,
                    seller_id BIGINT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE SET NULL,
                    FOREIGN KEY (buyer_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id BIGSERIAL PRIMARY KEY,
                    chat_id BIGINT NOT NULL,
                    sender_id BIGINT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (chat_id) REFERENCES chats (id) ON DELETE CASCADE,
                    FOREIGN KEY (sender_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    id BIGSERIAL PRIMARY KEY,
                    reporter_id BIGINT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id BIGINT NOT NULL,
                    reason TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (reporter_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS listing_images (
                    id BIGSERIAL PRIMARY KEY,
                    listing_id BIGINT NOT NULL,
                    image_url TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id BIGSERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    notif_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    entity_type TEXT,
                    entity_id BIGINT,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS offers (
                    id BIGSERIAL PRIMARY KEY,
                    listing_id BIGINT NOT NULL,
                    buyer_id BIGINT NOT NULL,
                    seller_id BIGINT NOT NULL,
                    created_by BIGINT NOT NULL,
                    parent_offer_id BIGINT,
                    accepted_by BIGINT,
                    offered_price DOUBLE PRECISION NOT NULL,
                    message TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE,
                    FOREIGN KEY (buyer_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (accepted_by) REFERENCES users (id) ON DELETE SET NULL,
                    FOREIGN KEY (parent_offer_id) REFERENCES offers (id) ON DELETE SET NULL
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id BIGSERIAL PRIMARY KEY,
                    listing_id BIGINT NOT NULL,
                    buyer_id BIGINT NOT NULL,
                    seller_id BIGINT NOT NULL,
                    offer_id BIGINT,
                    final_price DOUBLE PRECISION NOT NULL,
                    status TEXT NOT NULL DEFAULT 'completed',
                    completed_by BIGINT,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE,
                    FOREIGN KEY (buyer_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (offer_id) REFERENCES offers (id) ON DELETE SET NULL,
                    FOREIGN KEY (completed_by) REFERENCES users (id) ON DELETE SET NULL
                )
                """
            )

            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url TEXT")
            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS seller_bio TEXT")
            cur.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS created_by BIGINT")
            cur.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS parent_offer_id BIGINT")
            cur.execute("ALTER TABLE offers ADD COLUMN IF NOT EXISTS accepted_by BIGINT")
            cur.execute("UPDATE offers SET created_by = buyer_id WHERE created_by IS NULL")

        return

    with db_cursor(commit=True) as cur:
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                department TEXT,
                level TEXT,
                avatar_url TEXT,
                seller_bio TEXT,
                is_admin INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                seller_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                item_condition TEXT NOT NULL,
                price REAL NOT NULL,
                location TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER NOT NULL,
                listing_id INTEGER NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, listing_id),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER,
                buyer_id INTEGER NOT NULL,
                seller_id INTEGER NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE SET NULL,
                FOREIGN KEY (buyer_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                sender_id INTEGER NOT NULL,
                body TEXT NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (chat_id) REFERENCES chats (id) ON DELETE CASCADE,
                FOREIGN KEY (sender_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter_id INTEGER NOT NULL,
                target_type TEXT NOT NULL,
                target_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (reporter_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS listing_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL,
                image_url TEXT NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                notif_type TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                entity_type TEXT,
                entity_id INTEGER,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS offers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL,
                buyer_id INTEGER NOT NULL,
                seller_id INTEGER NOT NULL,
                created_by INTEGER NOT NULL,
                parent_offer_id INTEGER,
                accepted_by INTEGER,
                offered_price REAL NOT NULL,
                message TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE,
                FOREIGN KEY (buyer_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (accepted_by) REFERENCES users (id) ON DELETE SET NULL,
                FOREIGN KEY (parent_offer_id) REFERENCES offers (id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL,
                buyer_id INTEGER NOT NULL,
                seller_id INTEGER NOT NULL,
                offer_id INTEGER,
                final_price REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'completed',
                completed_by INTEGER,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (listing_id) REFERENCES listings (id) ON DELETE CASCADE,
                FOREIGN KEY (buyer_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (offer_id) REFERENCES offers (id) ON DELETE SET NULL,
                FOREIGN KEY (completed_by) REFERENCES users (id) ON DELETE SET NULL
            );
            """
        )

        # Lightweight schema migration for existing local DBs.
        cur.execute("PRAGMA table_info(users)")
        user_columns = {row[1] for row in cur.fetchall()}
        if "avatar_url" not in user_columns:
            cur.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT")
        if "seller_bio" not in user_columns:
            cur.execute("ALTER TABLE users ADD COLUMN seller_bio TEXT")

        cur.execute("PRAGMA table_info(offers)")
        offer_columns = {row[1] for row in cur.fetchall()}
        if "created_by" not in offer_columns:
            cur.execute("ALTER TABLE offers ADD COLUMN created_by INTEGER")
        if "parent_offer_id" not in offer_columns:
            cur.execute("ALTER TABLE offers ADD COLUMN parent_offer_id INTEGER")
        if "accepted_by" not in offer_columns:
            cur.execute("ALTER TABLE offers ADD COLUMN accepted_by INTEGER")
        cur.execute("UPDATE offers SET created_by = buyer_id WHERE created_by IS NULL")
