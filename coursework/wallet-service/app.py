import os

from flask import Flask, Response, jsonify
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from broker import wait_for_rabbit
from db import init_db
from event_store import EventStoreRepository
from metrics import refresh_projection_metrics
from read.controllers import create_read_blueprint
from read.projector import AccountProjector
from read.repository import ReadAccountRepository
from write.controllers import create_write_blueprint
from write.repository import WriteAccountRepository
from write.service import WriteAccountService


app = Flask(__name__)

event_store = EventStoreRepository()
read_repository = ReadAccountRepository()
write_repository = WriteAccountRepository()
projector = AccountProjector(event_store, read_repository)
write_service = WriteAccountService(event_store, write_repository, projector)

app.register_blueprint(create_write_blueprint(write_service))
app.register_blueprint(create_read_blueprint(read_repository, event_store, projector))


@app.get("/health")
def health():
    return jsonify({"status": "ok", "projection_status": projector.projection_status()})


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.get("/")
def index():
    return jsonify(
        {
            "service": "wallet-service",
            "write_api": [
                "POST /api/v1/write/accounts",
                "POST /api/v1/write/accounts/<account_id>/deposit",
                "POST /api/v1/write/accounts/<account_id>/withdraw",
            ],
            "read_api": [
                "GET /api/v1/read/accounts",
                "GET /api/v1/read/accounts/<account_id>",
                "GET /api/v1/read/accounts/<account_id>/events",
                "GET /api/v1/read/projections/status",
            ],
            "system_api": [
                "POST /api/v1/system/projections/rebuild",
            ],
        }
    )


@app.post("/api/v1/system/projections/rebuild")
def rebuild_projection():
    projector.rebuild_accounts_projection()
    status = projector.projection_status()
    refresh_projection_metrics(status)
    return jsonify({"message": "Projection rebuilt from event store", "projection_status": status})


if __name__ == "__main__":
    init_db()
    wait_for_rabbit()
    projector.rebuild_accounts_projection()
    refresh_projection_metrics(projector.projection_status())
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8091")))
