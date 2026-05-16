import os
import time
from uuid import uuid4

from flask import Flask, Response, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

from common import publish_event, wait_for_rabbit


app = Flask(__name__)
users = {}

users_created_total = Counter(
    "users_new_total",
    "Total number of users created since application start",
)

api_user_request_duration_seconds = Histogram(
    "api_user_request_duration_seconds",
    "Duration of user API requests",
    labelnames=("method", "endpoint"),
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0),
)

users_in_memory = Gauge(
    "users_in_memory",
    "Current number of users stored in application memory",
)


def maybe_sleep():
    delay = request.args.get("delay_seconds", "0").strip()
    if not delay:
        return
    delay_seconds = max(0.0, min(float(delay), 10.0))
    time.sleep(delay_seconds)


def timed_json_response(method_label, endpoint_label, callback):
    start = time.perf_counter()
    try:
        return callback()
    finally:
        elapsed = time.perf_counter() - start
        api_user_request_duration_seconds.labels(
            method=method_label,
            endpoint=endpoint_label,
        ).observe(elapsed)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.get("/api/v1/users")
def get_users():
    def handler():
        maybe_sleep()
        return jsonify({"users": list(users.values())})

    return timed_json_response("get", "/api/v1/users", handler)


@app.get("/api/v1/users/<user_id>")
def get_user(user_id):
    def handler():
        maybe_sleep()
        user = users.get(user_id)
        if user is None:
            return jsonify({"error": "User not found"}), 404
        return jsonify({"user": user})

    return timed_json_response("get", "/api/v1/users/<id>", handler)


@app.post("/api/v1/users")
def create_user():
    def handler():
        maybe_sleep()
        payload = request.get_json(silent=True) or {}
        name = payload.get("name", "").strip()
        email = payload.get("email", "").strip()

        if not name or not email:
            return jsonify({"error": "Fields 'name' and 'email' are required"}), 400

        user_id = str(uuid4())
        user = {
            "id": user_id,
            "name": name,
            "email": email,
        }
        users[user_id] = user
        users_in_memory.set(len(users))
        users_created_total.inc()

        event = {
            "event_type": "USER_CREATED",
            "user_id": user_id,
            "name": name,
            "email": email,
        }
        publish_event(event)

        return (
            jsonify(
                {
                    "message": "User created and event published",
                    "user": user,
                    "event": event,
                }
            ),
            201,
        )

    return timed_json_response("post", "/api/v1/users", handler)


if __name__ == "__main__":
    wait_for_rabbit()
    users_in_memory.set(0)
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8082")))
