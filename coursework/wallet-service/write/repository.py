class WriteAccountRepository:
    def load_account_from_events(self, account_id, event_store):
        events = event_store.load_events_for_aggregate(account_id)
        if not events:
            return None, []

        account = {
            "id": account_id,
            "student_id": "",
            "owner_name": "",
            "email": "",
            "balance": 0,
            "status": "UNKNOWN",
            "version": 0,
        }

        for event in events:
            payload = event["payload"]
            if event["event_type"] == "ACCOUNT_CREATED":
                account["student_id"] = payload["student_id"]
                account["owner_name"] = payload["owner_name"]
                account["email"] = payload["email"]
                account["status"] = "ACTIVE"
            elif event["event_type"] == "MONEY_DEPOSITED":
                account["balance"] += payload["amount"]
            elif event["event_type"] == "MONEY_WITHDRAWN":
                account["balance"] -= payload["amount"]
            account["version"] = event["event_version"]

        return account, events
