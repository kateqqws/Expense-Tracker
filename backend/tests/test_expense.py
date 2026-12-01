import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

from main import app, get_service
from expense.domain import AdviceUnavailable, Snapshot
from expense.ledger import Ledger
from expense.providers import MockProvider
from expense.service import ExpenseService
from datetime import date


class ExpenseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.provider = AsyncMock(wraps=MockProvider())
        service = ExpenseService(Ledger(Path(tmp.name)/"test.db"), self.provider)
        app.dependency_overrides[get_service] = lambda: service
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.tx = dict(tx_type="expense", amount=10, category="Транспорт", request_id=str(uuid4()))

    def post(self, **changes):
        return self.client.post("/api/transaction", json=self.tx | changes)

    def lookup(self):
        return self.client.get("/api/transaction/" + self.tx["request_id"])

    def test_income_and_expense(self):
        self.post(tx_type="income", amount=500, request_id=str(uuid4()))
        data = self.post().json()
        self.assertEqual((data["total_income"], data["total_expense"], data["monthly_balance"]), (500,10,490))
        self.assertTrue(data["ai_ready"])

    def test_cached_retry(self):
        first = self.post().json()
        self.assertEqual(first, self.post().json())
        self.provider.generate.assert_awaited_once()

    def test_changed_payload_conflict(self):
        self.post()
        self.assertEqual(self.post(amount=11).status_code, 409)

    def test_blank_category(self):
        self.assertEqual(self.post(category=" ").status_code, 400)
        self.assertEqual(self.lookup().status_code, 404)

    def test_invalid_amount(self):
        self.assertEqual(self.post(amount=0).status_code, 422)

    def test_provider_outage_then_recovery(self):
        self.provider.generate.side_effect = AdviceUnavailable()
        first = self.post()
        self.assertEqual(first.status_code, 200)
        self.assertFalse(first.json()["ai_ready"])
        self.provider.generate.side_effect = None
        second = self.post().json()
        self.assertTrue(second["ai_ready"])
        self.assertEqual(second["total_expense"], 10)

    def test_lookup_original_snapshot(self):
        old = self.post().json()
        self.post(amount=20, request_id=str(uuid4()))
        self.assertEqual(self.lookup().json(), old)
        self.assertEqual(self.provider.generate.await_count, 2)

    def test_unknown_id(self):
        self.assertEqual(self.lookup().status_code, 404)
        self.provider.generate.assert_not_awaited()

    def test_daily_limit(self):
        from expense.domain import Transaction
        tx = Transaction("income", 500, "Тест", "", None)
        snap = Snapshot.calculate("test", tx, 0, 100, date(2026,12,30))
        self.assertEqual(snap.daily, 200)
