import json
import os
import time
from datetime import datetime

import psycopg2
import redis
from flask import Flask, jsonify, request
from psycopg2.extras import RealDictCursor


app = Flask(__name__)


def db_settings():
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "lab2_db"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", "postgres"),
    }


def redis_settings():
    return {
        "host": os.getenv("REDIS_HOST", "localhost"),
        "port": int(os.getenv("REDIS_PORT", "6379")),
        "decode_responses": True,
    }


def get_connection():
    return psycopg2.connect(**db_settings())


def get_redis():
    return redis.Redis(**redis_settings())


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


def wait_for_redis(attempts=20, delay=2):
    last_error = None
    client = get_redis()
    for _ in range(attempts):
        try:
            client.ping()
            return
        except redis.RedisError as error:
            last_error = error
            time.sleep(delay)
    raise last_error


def init_db():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
        connection.commit()


def cache_key(student_id):
    return f"student:v1:{student_id}"


def ttl_seconds():
    return int(os.getenv("CACHE_TTL_SECONDS", "60"))


def serialize_student(row):
    student = dict(row)
    created_at = student.get("created_at")
    if isinstance(created_at, datetime):
        student["created_at"] = created_at.isoformat()
    return student


def get_student_from_db(student_id):
    with get_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT id, name, email, created_at
                FROM students
                WHERE id = %s;
                """,
                (student_id,),
            )
            row = cursor.fetchone()
    if row is None:
        return None
    return serialize_student(row)


def student_response(student, source):
    return jsonify({"source": source, "student": student})


@app.get("/health")
def health():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
    get_redis().ping()
    return jsonify({"status": "ok"})


@app.get("/api/v1/students")
def get_students():
    with get_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT id, name, email, created_at
                FROM students
                ORDER BY id;
                """
            )
            rows = cursor.fetchall()

    students = [serialize_student(row) for row in rows]
    return jsonify({"students": students})


@app.post("/api/v1/students")
def create_student():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name", "").strip()
    email = payload.get("email", "").strip()

    if not name or not email:
        return jsonify({"error": "Fields 'name' and 'email' are required"}), 400

    with get_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                INSERT INTO students (name, email)
                VALUES (%s, %s)
                RETURNING id, name, email, created_at;
                """,
                (name, email),
            )
            row = cursor.fetchone()
        connection.commit()

    return jsonify({"student": serialize_student(row)}), 201


@app.get("/api/v1/students/<int:student_id>")
def get_student(student_id):
    client = get_redis()
    cached_student = client.get(cache_key(student_id))
    if cached_student is not None:
        return student_response(json.loads(cached_student), "cache")

    student = get_student_from_db(student_id)
    if student is None:
        return jsonify({"error": "Student not found"}), 404

    client.set(cache_key(student_id), json.dumps(student), ex=ttl_seconds())
    return student_response(student, "db")


@app.put("/api/v1/students/<int:student_id>")
def update_student(student_id):
    payload = request.get_json(silent=True) or {}
    current_student = get_student_from_db(student_id)

    if current_student is None:
        return jsonify({"error": "Student not found"}), 404

    name = payload.get("name", current_student["name"]).strip()
    email = payload.get("email", current_student["email"]).strip()

    if not name or not email:
        return jsonify({"error": "Fields 'name' and 'email' cannot be empty"}), 400

    with get_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                UPDATE students
                SET name = %s, email = %s
                WHERE id = %s
                RETURNING id, name, email, created_at;
                """,
                (name, email, student_id),
            )
            row = cursor.fetchone()
        connection.commit()

    get_redis().delete(cache_key(student_id))
    return jsonify({"student": serialize_student(row), "cache": "evicted"})


@app.delete("/api/v1/students/<int:student_id>")
def delete_student(student_id):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM students
                WHERE id = %s
                RETURNING id;
                """,
                (student_id,),
            )
            deleted_row = cursor.fetchone()
        connection.commit()

    if deleted_row is None:
        return jsonify({"error": "Student not found"}), 404

    get_redis().delete(cache_key(student_id))
    return "", 204


if __name__ == "__main__":
    wait_for_db()
    wait_for_redis()
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8080")))
