from contextlib import contextmanager
import re
import sqlite3
import uuid
from pathlib import Path

from config.settings import settings


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@contextmanager
def _connect():
    database_path = Path(settings.USER_DATABASE_PATH)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)


def create_user(email, password_hash):
    user_id = uuid.uuid4().hex
    try:
        with _connect() as connection:
            connection.execute("""
                INSERT INTO users (id, email, password_hash)
                VALUES (?, ?, ?)
            """, (user_id, email, password_hash))
    except sqlite3.IntegrityError:
        return None
    return {"id": user_id, "email": email}


def get_user_by_email(email):
    with _connect() as connection:
        row = connection.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id):
    with _connect() as connection:
        row = connection.execute(
            "SELECT id, email FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None
