import os

from flask import Flask, jsonify

from db import init_db
from event_store import EventStoreRepository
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
    return jsonify({"status": "ok"})


@app.get("/")
def index():
    return jsonify(
        {
            "service": "lab5-cqrs-es",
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
    return jsonify(
        {
            "message": "Read model rebuilt from event store",
            "projection_status": projector.projection_status(),
        }
    )


if __name__ == "__main__":
    init_db()
    projector.rebuild_accounts_projection()
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8083")))
