import json

import pika

from common import connection_parameters, declare_topology, queue_name, wait_for_rabbit


def handle_message(channel, method, properties, body):
    event = json.loads(body.decode("utf-8"))
    print(
        "Notification service received event:",
        event,
        flush=True,
    )
    print(
        f"Notification sent to {event['email']} about new user {event['name']}",
        flush=True,
    )
    channel.basic_ack(delivery_tag=method.delivery_tag)


def main():
    wait_for_rabbit()
    connection = pika.BlockingConnection(connection_parameters())
    channel = connection.channel()
    declare_topology(channel)
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=queue_name(), on_message_callback=handle_message)
    print("Notification consumer is waiting for messages...", flush=True)
    channel.start_consuming()


if __name__ == "__main__":
    main()
