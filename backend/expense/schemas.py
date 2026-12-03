from .category import ExpenseCategory
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field

class TransactionIn(BaseModel):
    tx_type: Literal["expense", "income"]
    amount: float = Field(gt=0, allow_inf_nan=False)
    category: str
    comment: str = ""
    request_id: UUID | None = None


class SummaryOut(BaseModel):
    total_income: float
    total_expense: float
    monthly_balance: float
    daily_limit: float
    ai_advice: str
    ai_ready: bool
    request_id: str


def to_response(row):
    return SummaryOut(total_income=round(row.income, 2), total_expense=round(row.expense, 2),
                      monthly_balance=round(row.balance, 2), daily_limit=round(row.daily, 2),
                      ai_advice=row.advice or "Операцію збережено. AI-порада тимчасово недоступна.",
                      ai_ready=bool(row.advice), request_id=row.id)


class CategoryIn(BaseModel):
    description: str = Field(max_length=160)


class CategoryOut(BaseModel):
    category: ExpenseCategory | None
