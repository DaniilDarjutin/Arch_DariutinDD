from prometheus_client import Counter, Gauge, Histogram


wallet_commands_total = Counter(
    "wallet_commands_total",
    "Total number of processed wallet commands",
    labelnames=("command",),
)
wallet_events_published_total = Counter(
    "wallet_events_published_total",
    "Total number of wallet domain events published",
    labelnames=("event_type",),
)
wallet_api_request_duration_seconds = Histogram(
    "wallet_api_request_duration_seconds",
    "Duration of wallet API requests",
    labelnames=("method", "endpoint"),
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0),
)
wallet_accounts_in_read_model = Gauge(
    "wallet_accounts_in_read_model",
    "Number of accounts in the wallet read model",
)
wallet_event_store_events = Gauge(
    "wallet_event_store_events",
    "Number of events stored in wallet event store",
)
wallet_projection_in_sync = Gauge(
    "wallet_projection_in_sync",
    "Whether wallet projection is in sync with the event store",
)


def refresh_projection_metrics(status):
    wallet_accounts_in_read_model.set(status["accounts_in_read_model"])
    wallet_event_store_events.set(status["event_store_events"])
    wallet_projection_in_sync.set(1 if status["projection_in_sync"] else 0)
