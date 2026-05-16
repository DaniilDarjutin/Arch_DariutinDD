import time

from flask import Blueprint, jsonify, request

from metrics import wallet_api_request_duration_seconds


def create_read_blueprint(read_repository, event_store, projector):
    blueprint = Blueprint("read_api", __name__)

    def timed(endpoint_label, callback):
        start = time.perf_counter()
        try:
            return callback()
        finally:
            elapsed = time.perf_counter() - start
            wallet_api_request_duration_seconds.labels(
                method=request.method.lower(),
                endpoint=endpoint_label,
            ).observe(elapsed)

    @blueprint.get("/api/v1/read/accounts")
    def get_accounts():
        return timed("/api/v1/read/accounts", lambda: jsonify({"accounts": read_repository.get_all_accounts()}))

    @blueprint.get("/api/v1/read/accounts/<account_id>")
    def get_account(account_id):
        def handler():
            account = read_repository.get_account(account_id)
            if account is None:
                return jsonify({"error": "Account not found in read model"}), 404
            return jsonify({"account": account})

        return timed("/api/v1/read/accounts/<id>", handler)

    @blueprint.get("/api/v1/read/accounts/<account_id>/events")
    def get_account_events(account_id):
        def handler():
            events = event_store.load_events_for_aggregate(account_id)
            if not events:
                return jsonify({"error": "No events found for account"}), 404
            return jsonify({"events": events})

        return timed("/api/v1/read/accounts/<id>/events", handler)

    @blueprint.get("/api/v1/read/projections/status")
    def projection_status():
        return timed("/api/v1/read/projections/status", lambda: jsonify({"projection_status": projector.projection_status()}))

    return blueprint
