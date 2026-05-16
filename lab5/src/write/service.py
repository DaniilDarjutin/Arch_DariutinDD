from uuid import uuid4

from write.dtos import CreateAccountCommand, DepositMoneyCommand, WithdrawMoneyCommand


class WriteAccountService:
    def __init__(self, event_store, write_repository, projector):
        self.event_store = event_store
        self.write_repository = write_repository
        self.projector = projector

    def create_account(self, payload):
        owner_name = (payload.get("owner_name") or "").strip()
        email = (payload.get("email") or "").strip()

        if not owner_name or not email:
            raise ValueError("Fields 'owner_name' and 'email' are required")

        command = CreateAccountCommand(
            account_id=str(uuid4()),
            owner_name=owner_name,
            email=email,
        )

        event = self.event_store.append_event(
            aggregate_id=command.account_id,
            aggregate_type="balance_account",
            event_type="ACCOUNT_CREATED",
            event_version=1,
            payload={
                "account_id": command.account_id,
                "owner_name": command.owner_name,
                "email": command.email,
            },
        )
        self.projector.rebuild_accounts_projection()
        return event

    def deposit_money(self, account_id, payload):
        amount = self._parse_amount(payload)
        account, _ = self.write_repository.load_account_from_events(account_id, self.event_store)
        if account is None:
            raise LookupError("Account not found")

        command = DepositMoneyCommand(account_id=account_id, amount=amount)
        next_version = account["version"] + 1
        event = self.event_store.append_event(
            aggregate_id=command.account_id,
            aggregate_type="balance_account",
            event_type="MONEY_DEPOSITED",
            event_version=next_version,
            payload={
                "account_id": command.account_id,
                "amount": command.amount,
            },
        )
        self.projector.rebuild_accounts_projection()
        return event

    def withdraw_money(self, account_id, payload):
        amount = self._parse_amount(payload)
        account, _ = self.write_repository.load_account_from_events(account_id, self.event_store)
        if account is None:
            raise LookupError("Account not found")
        if account["balance"] < amount:
            raise ValueError("Insufficient funds")

        command = WithdrawMoneyCommand(account_id=account_id, amount=amount)
        next_version = account["version"] + 1
        event = self.event_store.append_event(
            aggregate_id=command.account_id,
            aggregate_type="balance_account",
            event_type="MONEY_WITHDRAWN",
            event_version=next_version,
            payload={
                "account_id": command.account_id,
                "amount": command.amount,
            },
        )
        self.projector.rebuild_accounts_projection()
        return event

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
