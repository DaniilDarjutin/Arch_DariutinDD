from db import get_connection


class AccountProjector:
    def __init__(self, event_store, read_repository):
        self.event_store = event_store
        self.read_repository = read_repository

    def rebuild_accounts_projection(self):
        accounts = {}
        for event in self.event_store.load_all_events():
            payload = event["payload"]
            account_id = event["aggregate_id"]

            if event["event_type"] == "ACCOUNT_CREATED":
                accounts[account_id] = {
                    "account_id": account_id,
                    "student_id": payload["student_id"],
                    "owner_name": payload["owner_name"],
                    "email": payload["email"],
                    "balance": 0,
                    "status": "ACTIVE",
                    "last_event_id": event["id"],
                    "updated_at": event["created_at"],
                }
            elif event["event_type"] == "MONEY_DEPOSITED" and account_id in accounts:
                accounts[account_id]["balance"] += payload["amount"]
                accounts[account_id]["last_event_id"] = event["id"]
                accounts[account_id]["updated_at"] = event["created_at"]
            elif event["event_type"] == "MONEY_WITHDRAWN" and account_id in accounts:
                accounts[account_id]["balance"] -= payload["amount"]
                accounts[account_id]["last_event_id"] = event["id"]
                accounts[account_id]["updated_at"] = event["created_at"]

        self.read_repository.replace_projection(list(accounts.values()))

    def projection_status(self):
        events = self.event_store.load_all_events()
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COALESCE(MAX(last_event_id), 0) AS last_applied_event_id
                FROM accounts_read_model
                """
            ).fetchone()
        event_store_last_id = events[-1]["id"] if events else 0
        return {
            "event_store_events": len(events),
            "accounts_in_read_model": row["total"],
            "last_applied_event_id": row["last_applied_event_id"],
            "projection_in_sync": row["last_applied_event_id"] == event_store_last_id,
        }
