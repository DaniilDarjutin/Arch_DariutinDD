import json
import os
import time

import pika


def rabbit_settings():
    return {
        "host": os.getenv("RABBITMQ_HOST", "localhost"),
        "port": int(os.getenv("RABBITMQ_PORT", "5672")),
        "username": os.getenv("RABBITMQ_USER", "guest"),
        "password": os.getenv("RABBITMQ_PASSWORD", "guest"),
    }


def exchange_name():
    return os.getenv("APP_EXCHANGE", "user.exchange")


def queue_name():
    return os.getenv("APP_QUEUE", "user.events")


def routing_key():
    return os.getenv("APP_ROUTING_KEY", "user.created")


def binding_key():
    return os.getenv("APP_BINDING_KEY", "user.#")


def connection_parameters():
    settings = rabbit_settings()
    credentials = pika.PlainCredentials(settings["username"], settings["password"])
    return pika.ConnectionParameters(
        host=settings["host"],
        port=settings["port"],
        credentials=credentials,
        heartbeat=60,
    )


def wait_for_rabbit(attempts=30, delay=2):
    last_error = None
    for _ in range(attempts):
        try:
            connection = pika.BlockingConnection(connection_parameters())
            connection.close()
            return
        except pika.exceptions.AMQPError as error:
            last_error = error
            time.sleep(delay)
    raise last_error


def declare_topology(channel):
    channel.exchange_declare(exchange=exchange_name(), exchange_type="topic", durable=True)
    channel.queue_declare(queue=queue_name(), durable=True)
    channel.queue_bind(
        exchange=exchange_name(),
        queue=queue_name(),
        routing_key=binding_key(),
    )


def publish_event(payload):
    connection = pika.BlockingConnection(connection_parameters())
    try:
        channel = connection.channel()
        declare_topology(channel)
        channel.basic_publish(
            exchange=exchange_name(),
            routing_key=routing_key(),
            body=json.dumps(payload),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
            ),
        )
    finally:
        connection.close()
