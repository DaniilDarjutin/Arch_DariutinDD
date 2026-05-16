import os
import time
from flask import Flask, jsonify
import psycopg2
from psycopg2.extras import RealDictCursor


app = Flask(__name__)


def db_settings():
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "lab1_db"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", "postgres"),
    }


def get_connection():
    return psycopg2.connect(**db_settings())


def wait_for_db(attempts=20, delay=2):
    last_error = None
    for _ in range(attempts):
        try:
            with get_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1;")
            return
        except psycopg2.Error as error:
            last_error = error
            time.sleep(delay)
    raise last_error


def init_db():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS requests (
                    id SERIAL PRIMARY KEY,
                    path TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
        connection.commit()


@app.get("/health")
def health():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
    return jsonify({"status": "ok"})


@app.get("/api/v1/get")
def get_requests():
    with get_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                INSERT INTO requests (path)
                VALUES (%s)
                RETURNING id, path, created_at;
                """,
                ("/api/v1/get",),
            )
            current_request = cursor.fetchone()
            cursor.execute(
                """
                SELECT id, path, created_at
                FROM requests
                ORDER BY id;
                """
            )
            requests_history = cursor.fetchall()
        connection.commit()

    return jsonify(
        {
            "message": "Request saved",
            "current_request": current_request,
            "requests_history": requests_history,
        }
    )


if __name__ == "__main__":
    wait_for_db()
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8080")))
