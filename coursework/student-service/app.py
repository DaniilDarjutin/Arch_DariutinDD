import json
import os
import time
from datetime import datetime

import psycopg2
import redis
from flask import Flask, Response, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from psycopg2.extras import RealDictCursor

from broker import publish_event, wait_for_rabbit


app = Flask(__name__)

students_created_total = Counter(
    "student_created_total",
    "Total number of students created",
)
student_cache_hits_total = Counter(
    "student_cache_hits_total",
    "Total number of cache hits for single student reads",
)
student_cache_misses_total = Counter(
    "student_cache_misses_total",
    "Total number of cache misses for single student reads",
)
student_events_published_total = Counter(
    "student_events_published_total",
    "Total number of student events published to RabbitMQ",
    labelnames=("event_type",),
)
student_current_total = Gauge(
    "student_current_total",
    "Current number of students stored in PostgreSQL",
)
student_api_request_duration_seconds = Histogram(
    "student_api_request_duration_seconds",
    "Duration of student service API requests",
    labelnames=("method", "endpoint"),
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0),
)


def db_settings():
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "students_db"),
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


def wait_for_db(attempts=30, delay=2):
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


def wait_for_redis(attempts=30, delay=2):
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
    refresh_students_gauge()


def refresh_students_gauge():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM students;")
            total = cursor.fetchone()[0]
    student_current_total.set(total)


def cache_key(student_id):
    return f"coursework:student:{student_id}"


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


def timed_json_response(method_label, endpoint_label, callback):
    start = time.perf_counter()
    try:
        return callback()
    finally:
        elapsed = time.perf_counter() - start
        student_api_request_duration_seconds.labels(
            method=method_label,
            endpoint=endpoint_label,
        ).observe(elapsed)


def publish_student_event(event_type, routing_key, student):
    event = {
        "event_type": event_type,
        "student_id": student["id"],
        "name": student["name"],
        "email": student["email"],
        "created_at": student.get("created_at"),
    }
    publish_event(event, routing_key)
    student_events_published_total.labels(event_type=event_type).inc()
    return event


@app.get("/health")
def health():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
    get_redis().ping()
    return jsonify({"status": "ok"})


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.get("/api/v1/students")
def get_students():
    def handler():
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

    return timed_json_response("get", "/api/v1/students", handler)


@app.post("/api/v1/students")
def create_student():
    def handler():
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

        student = serialize_student(row)
        refresh_students_gauge()
        students_created_total.inc()
        event = publish_student_event("STUDENT_CREATED", "student.created", student)
        return jsonify({"student": student, "event": event}), 201

    return timed_json_response("post", "/api/v1/students", handler)


@app.get("/api/v1/students/<int:student_id>")
def get_student(student_id):
    def handler():
        client = get_redis()
        cached_student = client.get(cache_key(student_id))
        if cached_student is not None:
            student_cache_hits_total.inc()
            return jsonify({"source": "cache", "student": json.loads(cached_student)})

        student_cache_misses_total.inc()
        student = get_student_from_db(student_id)
        if student is None:
            return jsonify({"error": "Student not found"}), 404

        client.set(cache_key(student_id), json.dumps(student), ex=ttl_seconds())
        return jsonify({"source": "db", "student": student})

    return timed_json_response("get", "/api/v1/students/<id>", handler)


@app.put("/api/v1/students/<int:student_id>")
def update_student(student_id):
    def handler():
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

        student = serialize_student(row)
        get_redis().delete(cache_key(student_id))
        event = publish_student_event("STUDENT_UPDATED", "student.updated", student)
        return jsonify({"student": student, "cache": "evicted", "event": event})

    return timed_json_response("put", "/api/v1/students/<id>", handler)


@app.delete("/api/v1/students/<int:student_id>")
def delete_student(student_id):
    def handler():
        current_student = get_student_from_db(student_id)
        if current_student is None:
            return jsonify({"error": "Student not found"}), 404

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
                cursor.fetchone()
            connection.commit()

        get_redis().delete(cache_key(student_id))
        refresh_students_gauge()
        event = publish_student_event("STUDENT_DELETED", "student.deleted", current_student)
        return jsonify({"message": "Student deleted", "event": event})

    return timed_json_response("delete", "/api/v1/students/<id>", handler)


if __name__ == "__main__":
    wait_for_db()
    wait_for_redis()
    wait_for_rabbit()
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8090")))
