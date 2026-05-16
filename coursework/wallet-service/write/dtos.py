from dataclasses import dataclass


@dataclass
class CreateAccountCommand:
    account_id: str
    student_id: str
    owner_name: str
    email: str


@dataclass
class DepositMoneyCommand:
    account_id: str
    amount: int


@dataclass
class WithdrawMoneyCommand:
    account_id: str
    amount: int
