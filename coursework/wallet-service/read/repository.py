from db import get_connection
from read.dtos import AccountReadModel


class ReadAccountRepository:
    def replace_projection(self, accounts):
        with get_connection() as connection:
            connection.execute("DELETE FROM accounts_read_model")
            for account in accounts:
                connection.execute(
                    """
                    INSERT INTO accounts_read_model (
                        account_id,
                        student_id,
                        owner_name,
                        email,
                        balance,
                        status,
                        last_event_id,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        account["account_id"],
                        account["student_id"],
                        account["owner_name"],
                        account["email"],
                        account["balance"],
                        account["status"],
                        account["last_event_id"],
                        account["updated_at"],
                    ),
                )

    def get_all_accounts(self):
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT account_id, student_id, owner_name, email, balance, status, last_event_id, updated_at
                FROM accounts_read_model
                ORDER BY updated_at DESC, account_id ASC
                """
            ).fetchall()
        return [self._row_to_model(row) for row in rows]

    def get_account(self, account_id):
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT account_id, student_id, owner_name, email, balance, status, last_event_id, updated_at
                FROM accounts_read_model
                WHERE account_id = ?
                """,
                (account_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_model(row)

    @staticmethod
    def _row_to_model(row):
        model = AccountReadModel(
            account_id=row["account_id"],
            student_id=row["student_id"],
            owner_name=row["owner_name"],
            email=row["email"],
            balance=row["balance"],
            status=row["status"],
            last_event_id=row["last_event_id"],
            updated_at=row["updated_at"],
        )
        return {
            "account_id": model.account_id,
            "student_id": model.student_id,
            "owner_name": model.owner_name,
            "email": model.email,
            "balance": model.balance,
            "status": model.status,
            "last_event_id": model.last_event_id,
            "updated_at": model.updated_at,
        }
