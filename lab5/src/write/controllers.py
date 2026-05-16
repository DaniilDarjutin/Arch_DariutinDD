from flask import Blueprint, jsonify, request


def create_write_blueprint(write_service):
    blueprint = Blueprint("write_api", __name__)

    @blueprint.post("/api/v1/write/accounts")
    def create_account():
        payload = request.get_json(silent=True) or {}
        try:
            event = write_service.create_account(payload)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return (
            jsonify(
                {
                    "message": "Command CreateAccount processed",
                    "event": event,
                }
            ),
            201,
        )

    @blueprint.post("/api/v1/write/accounts/<account_id>/deposit")
    def deposit_money(account_id):
        payload = request.get_json(silent=True) or {}
        try:
            event = write_service.deposit_money(account_id, payload)
        except LookupError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify(
            {
                "message": "Command DepositMoney processed",
                "event": event,
            }
        )

    @blueprint.post("/api/v1/write/accounts/<account_id>/withdraw")
    def withdraw_money(account_id):
        payload = request.get_json(silent=True) or {}
        try:
            event = write_service.withdraw_money(account_id, payload)
        except LookupError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify(
            {
                "message": "Command WithdrawMoney processed",
                "event": event,
            }
        )

    return blueprint
