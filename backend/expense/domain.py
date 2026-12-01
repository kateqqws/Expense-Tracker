from dataclasses import dataclass
from datetime import date
import calendar
from typing import Protocol
from uuid import UUID


class InvalidCategory(Exception):
    pass


class RequestConflict(Exception):
    pass


class UnknownTransaction(Exception):
    pass


class AdviceUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Transaction:
    tx_type: str
    amount: float
    category: str
    comment: str
    request_id: UUID | None


@dataclass(frozen=True)
class Snapshot:
    income: float
    expense: float
    balance: float
    daily: float
    advice: str | None
    id: str

    @classmethod
    def calculate(cls, key, tx, income, expense, today: date):
        if tx.tx_type == "income":
            income += tx.amount
        else:
            expense += tx.amount
        balance = income - expense
        remaining = calendar.monthrange(today.year, today.month)[1] - today.day + 1
        return cls(income, expense, balance, max(0, balance / remaining), None, key)


class AdviceProvider(Protocol):
    async def generate(self, tx: Transaction, snapshot: Snapshot) -> str: ...
