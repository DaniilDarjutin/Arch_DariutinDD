from flask import Blueprint, jsonify, request

from metrics import wallet_api_request_duration_seconds


def create_write_blueprint(write_service):
    blueprint = Blueprint("write_api", __name__)

    def timed(endpoint_label, callback):
        import time

        start = time.perf_counter()
        try:
            return callback()
        finally:
            elapsed = time.perf_counter() - start
            wallet_api_request_duration_seconds.labels(
                method=request.method.lower(),
                endpoint=endpoint_label,
            ).observe(elapsed)

    @blueprint.post("/api/v1/write/accounts")
    def create_account():
        def handler():
            payload = request.get_json(silent=True) or {}
            try:
                event = write_service.create_account(payload)
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"message": "Command CreateAccount processed", "event": event}), 201

        return timed("/api/v1/write/accounts", handler)

    @blueprint.post("/api/v1/write/accounts/<account_id>/deposit")
    def deposit_money(account_id):
        def handler():
            payload = request.get_json(silent=True) or {}
            try:
                event = write_service.deposit_money(account_id, payload)
            except LookupError as exc:
                return jsonify({"error": str(exc)}), 404
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"message": "Command DepositMoney processed", "event": event})

        return timed("/api/v1/write/accounts/<id>/deposit", handler)

    @blueprint.post("/api/v1/write/accounts/<account_id>/withdraw")
    def withdraw_money(account_id):
        def handler():
            payload = request.get_json(silent=True) or {}
            try:
                event = write_service.withdraw_money(account_id, payload)
            except LookupError as exc:
                return jsonify({"error": str(exc)}), 404
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"message": "Command WithdrawMoney processed", "event": event})

        return timed("/api/v1/write/accounts/<id>/withdraw", handler)

    return blueprint
