import json
import os
import threading
import time
from datetime import UTC, datetime

import pika
from flask import Flask, Response, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest


app = Flask(__name__)
notifications = []
notifications_lock = threading.Lock()
consumer_started = False
consumer_thread = None

notification_events_processed_total = Counter(
    "notification_events_processed_total",
    "Total number of consumed events in notification service",
    labelnames=("event_type",),
)
notification_records_total = Gauge(
    "notification_records_total",
    "Current number of notification records stored in memory",
)
notification_consumer_connected = Gauge(
    "notification_consumer_connected",
    "Whether the notification consumer is connected to RabbitMQ",
)
notification_api_request_duration_seconds = Histogram(
    "notification_api_request_duration_seconds",
    "Duration of notification API requests",
    labelnames=("method", "endpoint"),
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0),
)


def rabbit_settings():
    return {
        "host": os.getenv("RABBITMQ_HOST", "localhost"),
        "port": int(os.getenv("RABBITMQ_PORT", "5672")),
        "username": os.getenv("RABBITMQ_USER", "guest"),
        "password": os.getenv("RABBITMQ_PASSWORD", "guest"),
    }


def exchange_name():
    return os.getenv("APP_EXCHANGE", "campus.events")


def queue_name():
    return os.getenv("APP_QUEUE", "coursework.notifications")


def binding_key():
    return os.getenv("APP_BINDING_KEY", "#")


def connection_parameters():
    settings = rabbit_settings()
    credentials = pika.PlainCredentials(settings["username"], settings["password"])
    return pika.ConnectionParameters(
        host=settings["host"],
        port=settings["port"],
        credentials=credentials,
        heartbeat=60,
    )


def declare_topology(channel):
    channel.exchange_declare(exchange=exchange_name(), exchange_type="topic", durable=True)
    channel.queue_declare(queue=queue_name(), durable=True)
    channel.queue_bind(exchange=exchange_name(), queue=queue_name(), routing_key=binding_key())


def append_notification(payload, routing_key):
    event_type = payload.get("event_type", "UNKNOWN")
    record = {
        "id": len(notifications) + 1,
        "routing_key": routing_key,
        "event_type": event_type,
        "payload": payload,
        "received_at": datetime.now(UTC).isoformat(),
    }
    with notifications_lock:
        notifications.append(record)
        if len(notifications) > 100:
            del notifications[:-100]
        notification_records_total.set(len(notifications))
    notification_events_processed_total.labels(event_type=event_type).inc()


def consumer_loop():
    while True:
        connection = None
        try:
            connection = pika.BlockingConnection(connection_parameters())
            channel = connection.channel()
            declare_topology(channel)
            notification_consumer_connected.set(1)

            def callback(_channel, method, _properties, body):
                payload = json.loads(body.decode("utf-8"))
                append_notification(payload, method.routing_key)
                _channel.basic_ack(delivery_tag=method.delivery_tag)

            channel.basic_qos(prefetch_count=20)
            channel.basic_consume(queue=queue_name(), on_message_callback=callback)
            channel.start_consuming()
        except Exception:
            notification_consumer_connected.set(0)
            time.sleep(2)
        finally:
            if connection is not None and connection.is_open:
                connection.close()


def ensure_consumer_started():
    global consumer_started, consumer_thread
    if consumer_started:
        return
    consumer_thread = threading.Thread(target=consumer_loop, daemon=True)
    consumer_thread.start()
    consumer_started = True


def timed(endpoint_label, callback):
    start = time.perf_counter()
    try:
        return callback()
    finally:
        elapsed = time.perf_counter() - start
        notification_api_request_duration_seconds.labels(
            method=request.method.lower(),
            endpoint=endpoint_label,
        ).observe(elapsed)


@app.get("/health")
def health():
    def handler():
        return jsonify(
            {
                "status": "ok",
                "consumer_started": consumer_started,
                "consumer_connected": bool(notification_consumer_connected._value.get()),
                "notifications_count": int(notification_records_total._value.get()),
            }
        )

    return timed("/health", handler)


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.get("/api/v1/notifications")
def get_notifications():
    def handler():
        limit = max(1, min(int(request.args.get("limit", "20")), 100))
        with notifications_lock:
            data = list(reversed(notifications[-limit:]))
        return jsonify({"notifications": data})

    return timed("/api/v1/notifications", handler)


@app.get("/")
def index():
    def handler():
        return jsonify(
            {
                "service": "notification-service",
                "endpoints": [
                    "GET /health",
                    "GET /metrics",
                    "GET /api/v1/notifications",
                ],
            }
        )

    return timed("/", handler)


if __name__ == "__main__":
    ensure_consumer_started()
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8092")))
