from contextlib import closing
from datetime import date
import sqlite3

from .domain import RequestConflict, Snapshot, UnknownTransaction

CREATE = """CREATE TABLE IF NOT EXISTS ledger (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, amount REAL NOT NULL,
    category TEXT NOT NULL, comment TEXT NOT NULL, income REAL NOT NULL,
    expense REAL NOT NULL, balance REAL NOT NULL, daily REAL NOT NULL, advice TEXT)"""


class Ledger:
    def __init__(self, path):
        self.path = path

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def snapshot(row):
        return Snapshot(**{name: row[name] for name in Snapshot.__dataclass_fields__})

    def record_once(self, key, tx):
        with closing(self.connect()) as db, db:
            db.execute(CREATE)
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM ledger WHERE id=?", (key,)).fetchone()
            payload = (tx.tx_type, tx.amount, tx.category, tx.comment)
            if row:
                if tuple(row[k] for k in ("kind", "amount", "category", "comment")) != payload:
                    raise RequestConflict()
                return self.snapshot(row)
            previous = db.execute("SELECT income, expense FROM ledger ORDER BY rowid DESC LIMIT 1").fetchone()
            income, expense = tuple(previous) if previous else (0, 0)
            snap = Snapshot.calculate(key, tx, income, expense, date.today())
            db.execute("INSERT INTO ledger VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                       (key, *payload, snap.income, snap.expense, snap.balance, snap.daily))
            return snap

    def save_advice(self, key, advice):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE ledger SET advice=COALESCE(advice, ?) WHERE id=?", (advice, key))
            return db.execute("SELECT advice FROM ledger WHERE id=?", (key,)).fetchone()[0]

    def get(self, key):
        with closing(self.connect()) as db:
            db.execute(CREATE)
            row = db.execute("SELECT * FROM ledger WHERE id=?", (key,)).fetchone()
            if row is None:
                raise UnknownTransaction()
            return self.snapshot(row)
