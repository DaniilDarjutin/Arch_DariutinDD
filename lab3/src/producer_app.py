import os
from uuid import uuid4

from flask import Flask, jsonify, request

from common import publish_event, wait_for_rabbit


app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/api/v1/users")
def create_user():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name", "").strip()
    email = payload.get("email", "").strip()

    if not name or not email:
        return jsonify({"error": "Fields 'name' and 'email' are required"}), 400

    user = {
        "id": str(uuid4()),
        "name": name,
        "email": email,
    }

    event = {
        "event_type": "USER_CREATED",
        "user_id": user["id"],
        "name": user["name"],
        "email": user["email"],
    }
    publish_event(event)

    return jsonify(
        {
            "message": "User created and event published",
            "user": user,
            "event": event,
        }
    ), 201


if __name__ == "__main__":
    wait_for_rabbit()
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8081")))
