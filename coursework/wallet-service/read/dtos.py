from dataclasses import dataclass


@dataclass
class AccountReadModel:
    account_id: str
    student_id: str
    owner_name: str
    email: str
    balance: int
    status: str
    last_event_id: int
    updated_at: str
