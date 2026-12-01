import asyncio
import calendar
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from google import genai
from pydantic import BaseModel, Field

app = FastAPI(title="Expense Tracker AI API")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                      http_options={"timeout": 20000, "retry_options": {"attempts": 1}})
DB = Path(__file__).with_name("expense_ledger.sqlite3")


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


def record_once(key, tx):
    # Store the operation and its original balance snapshot in one transaction.
    with closing(sqlite3.connect(DB, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS ledger (
            id TEXT PRIMARY KEY, kind TEXT NOT NULL, amount REAL NOT NULL,
            category TEXT NOT NULL, comment TEXT NOT NULL, income REAL NOT NULL,
            expense REAL NOT NULL, balance REAL NOT NULL, daily REAL NOT NULL,
            advice TEXT)""")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM ledger WHERE id=?", (key,)).fetchone()
        payload = (tx.tx_type, tx.amount, tx.category, tx.comment)
        if row:
            if tuple(row[k] for k in ("kind", "amount", "category", "comment")) != payload:
                raise HTTPException(409, "Цей ідентифікатор належить іншій операції.")
            return dict(row)
        previous = db.execute("SELECT income, expense FROM ledger ORDER BY rowid DESC LIMIT 1").fetchone()
        income, expense = tuple(previous) if previous else (0, 0)
        if tx.tx_type == "income":
            income += tx.amount
        else:
            expense += tx.amount
        balance = income - expense
        today = date.today()
        days = calendar.monthrange(today.year, today.month)[1] - today.day + 1
        daily = max(0, balance / days)
        db.execute("INSERT INTO ledger VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                   (key, *payload, income, expense, balance, daily))
        return dict(db.execute("SELECT * FROM ledger WHERE id=?", (key,)).fetchone())


def save_advice(key, advice):
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("UPDATE ledger SET advice=COALESCE(advice, ?) WHERE id=?", (advice, key))
        return db.execute("SELECT advice FROM ledger WHERE id=?", (key,)).fetchone()[0]


@app.post("/api/transaction", response_model=SummaryOut)
async def add_transaction(tx: TransactionIn):
    if not tx.category.strip():
        raise HTTPException(400, "Категорія не може бути порожньою")
    key = str(tx.request_id or uuid4())
    row = await asyncio.to_thread(record_once, key, tx)
    advice = row["advice"]
    if not advice:
        prompt = (f"Операція: {tx.tx_type}, {tx.amount} грн, категорія: {tx.category}. "
                  f"Коментар: {tx.comment}. Залишок: {row['balance']:.2f} грн. "
                  f"Денний ліміт: {row['daily']:.2f} грн. Дай одну коротку пораду українською.")
        try:
            answer = await asyncio.wait_for(client.aio.models.generate_content(
                model="gemini-3.1-flash-lite", contents=prompt), timeout=12)
            advice = (answer.text or "").strip()
        except Exception as error:
            print("Gemini:", type(error).__name__, getattr(error, "code", ""), flush=True)
        if advice:
            advice = await asyncio.to_thread(save_advice, key, advice)
    return SummaryOut(total_income=round(row["income"], 2), total_expense=round(row["expense"], 2),
                      monthly_balance=round(row["balance"], 2), daily_limit=round(row["daily"], 2),
                      request_id=key, ai_ready=bool(advice),
                      ai_advice=advice or "Операцію збережено. AI-порада тимчасово недоступна.")
