from backend.auth import hash_password
from backend.db import db_cursor, init_db


def seed() -> None:
    init_db()

    with db_cursor(commit=True) as cur:
        cur.execute("SELECT COUNT(*) AS count FROM users")
        if cur.fetchone()["count"] > 0:
            print("Seed skipped: database already has users.")
            return

        users = [
            ("Admin User", "admin@bazehub.com", hash_password("AdminPass123!"), "ICT", "500", 1),
            ("Ariana", "ariana@student.baze.edu.ng", hash_password("Ariana123!"), "Computer Science", "400", 0),
            ("Mustapha", "mustapha@student.baze.edu.ng", hash_password("Mustapha123!"), "Economics", "300", 0),
        ]

        cur.executemany(
            """
            INSERT INTO users (full_name, email, password_hash, department, level, is_admin)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            users,
        )

        listings = [
            (2, "HP Laptop 8GB RAM", "Neat laptop for assignments and coding", "Electronics", "used", 240000, "Hostel B"),
            (3, "Microeconomics Textbook", "Clean copy, highlighted notes inside", "Books", "used", 8000, "Main Campus"),
            (2, "Desk Chair", "Comfortable reading chair", "Furniture", "used", 30000, "Hostel A"),
        ]

        cur.executemany(
            """
            INSERT INTO listings (seller_id, title, description, category, item_condition, price, location)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            listings,
        )

    print("Seed complete.")


if __name__ == "__main__":
    seed()
