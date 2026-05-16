import os
import sqlite3
from contextlib import contextmanager


DATABASE_PATH = os.getenv("DATABASE_PATH", "/tmp/wallet.db")


def _connect():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def get_connection():
    connection = _connect()
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db():
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS event_store (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                aggregate_id TEXT NOT NULL,
                aggregate_type TEXT NOT NULL,
                event_type TEXT NOT NULL,
                event_version INTEGER NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS accounts_read_model (
                account_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                owner_name TEXT NOT NULL,
                email TEXT NOT NULL,
                balance INTEGER NOT NULL,
                status TEXT NOT NULL,
                last_event_id INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
