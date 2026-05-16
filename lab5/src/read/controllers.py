from flask import Blueprint, jsonify


def create_read_blueprint(read_repository, event_store, projector):
    blueprint = Blueprint("read_api", __name__)

    @blueprint.get("/api/v1/read/accounts")
    def get_accounts():
        return jsonify({"accounts": read_repository.get_all_accounts()})

    @blueprint.get("/api/v1/read/accounts/<account_id>")
    def get_account(account_id):
        account = read_repository.get_account(account_id)
        if account is None:
            return jsonify({"error": "Account not found in read model"}), 404
        return jsonify({"account": account})

    @blueprint.get("/api/v1/read/accounts/<account_id>/events")
    def get_account_events(account_id):
        events = event_store.load_events_for_aggregate(account_id)
        if not events:
            return jsonify({"error": "No events found for account"}), 404
        return jsonify({"events": events})

    @blueprint.get("/api/v1/read/projections/status")
    def projection_status():
        return jsonify({"projection_status": projector.projection_status()})

    return blueprint
