from broker import publish_event
from metrics import refresh_projection_metrics, wallet_commands_total, wallet_events_published_total
from write.dtos import CreateAccountCommand, DepositMoneyCommand, WithdrawMoneyCommand


class WriteAccountService:
    def __init__(self, event_store, write_repository, projector):
        self.event_store = event_store
        self.write_repository = write_repository
        self.projector = projector

    def create_account(self, payload):
        student_id = str(payload.get("student_id", "")).strip()
        owner_name = (payload.get("owner_name") or "").strip()
        email = (payload.get("email") or "").strip()

        if not student_id or not owner_name or not email:
            raise ValueError("Fields 'student_id', 'owner_name' and 'email' are required")

        command = CreateAccountCommand(
            account_id=f"student-{student_id}",
            student_id=student_id,
            owner_name=owner_name,
            email=email,
        )
        existing_account, _ = self.write_repository.load_account_from_events(
            command.account_id,
            self.event_store,
        )
        if existing_account is not None:
            raise ValueError("Account already exists for this student")

        event = self.event_store.append_event(
            aggregate_id=command.account_id,
            aggregate_type="student_wallet",
            event_type="ACCOUNT_CREATED",
            event_version=1,
            payload={
                "account_id": command.account_id,
                "student_id": command.student_id,
                "owner_name": command.owner_name,
                "email": command.email,
            },
        )
        wallet_commands_total.labels(command="CreateAccount").inc()
        self._rebuild_projection()
        self._publish_domain_event(event, "wallet.account_created")
        return event

    def deposit_money(self, account_id, payload):
        amount = self._parse_amount(payload)
        account, _ = self.write_repository.load_account_from_events(account_id, self.event_store)
        if account is None:
            raise LookupError("Account not found")

        command = DepositMoneyCommand(account_id=account_id, amount=amount)
        event = self.event_store.append_event(
            aggregate_id=command.account_id,
            aggregate_type="student_wallet",
            event_type="MONEY_DEPOSITED",
            event_version=account["version"] + 1,
            payload={
                "account_id": command.account_id,
                "student_id": account["student_id"],
                "amount": command.amount,
            },
        )
        wallet_commands_total.labels(command="DepositMoney").inc()
        self._rebuild_projection()
        self._publish_domain_event(event, "wallet.money_deposited")
        return event

    def withdraw_money(self, account_id, payload):
        amount = self._parse_amount(payload)
        account, _ = self.write_repository.load_account_from_events(account_id, self.event_store)
        if account is None:
            raise LookupError("Account not found")
        if account["balance"] < amount:
            raise ValueError("Insufficient funds")

        command = WithdrawMoneyCommand(account_id=account_id, amount=amount)
        event = self.event_store.append_event(
            aggregate_id=command.account_id,
            aggregate_type="student_wallet",
            event_type="MONEY_WITHDRAWN",
            event_version=account["version"] + 1,
            payload={
                "account_id": command.account_id,
                "student_id": account["student_id"],
                "amount": command.amount,
            },
        )
        wallet_commands_total.labels(command="WithdrawMoney").inc()
        self._rebuild_projection()
        self._publish_domain_event(event, "wallet.money_withdrawn")
        return event

    def _rebuild_projection(self):
        self.projector.rebuild_accounts_projection()
        refresh_projection_metrics(self.projector.projection_status())

    @staticmethod
    def _publish_domain_event(event, routing_key):
        publish_event(
            {
                "event_type": event["event_type"],
                "account_id": event["aggregate_id"],
                "payload": event["payload"],
                "created_at": event["created_at"],
            },
            routing_key,
        )
        wallet_events_published_total.labels(event_type=event["event_type"]).inc()

    @staticmethod
    def _parse_amount(payload):
        amount = payload.get("amount")
        if isinstance(amount, bool) or amount is None:
            raise ValueError("Field 'amount' must be a positive integer")
        try:
            amount = int(amount)
        except (TypeError, ValueError) as exc:
            raise ValueError("Field 'amount' must be a positive integer") from exc
        if amount <= 0:
            raise ValueError("Field 'amount' must be a positive integer")
        return amount
