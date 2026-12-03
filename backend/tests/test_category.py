import asyncio
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from expense.config import Settings
from expense.domain import AdviceUnavailable
from expense.providers import GeminiProvider, MockProvider
from main import app, get_provider, get_settings, get_service


class CategoryTests(unittest.TestCase):
    def setUp(self):
        self.provider = AsyncMock(wraps=MockProvider())
        app.dependency_overrides[get_provider] = lambda: self.provider
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def suggest(self, description):
        return self.client.post("/api/category/suggest", json={"description": description})

    def test_control_examples(self):
        examples_path = Path(__file__).parents[1] / "checks" / "category_examples.json"
        for example in json.loads(examples_path.read_text(encoding="utf-8")):
            with self.subTest(description=example["description"]):
                response = self.suggest(example["description"])
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"category": example["expected"]})

    def test_validation_before_provider(self):
        for description in ("  ", "12", "123456", "а" * 161):
            with self.subTest(description=description):
                self.assertEqual(self.suggest(description).status_code, 422)
        self.provider.classify.assert_not_awaited()

    def test_normalizes_input_and_output(self):
        self.provider.classify.return_value = "  TRANSPORT\n"
        self.assertEqual(self.suggest("  квиток   на  трамвай  ").json(), {"category": "transport"})
        self.provider.classify.assert_awaited_once_with("квиток на трамвай")

    def test_unexpected_model_output(self):
        self.provider.classify.return_value = "Категорія: транспорт"
        self.assertEqual(self.suggest("Квиток на трамвай").status_code, 502)

    def test_blank_model_output(self):
        self.provider.classify.return_value = " "
        self.assertEqual(self.suggest("Квиток на трамвай").json(), {"category": None})

    def test_provider_failure_then_retry(self):
        self.provider.classify.side_effect = [AdviceUnavailable(), "housing"]
        self.assertEqual(self.suggest("Сплачено за оренду").status_code, 503)
        self.assertEqual(self.suggest("Сплачено за оренду").json(), {"category": "housing"})

    def test_suggestion_does_not_record_expense(self):
        with tempfile.TemporaryDirectory() as sandbox:
            db = Path(sandbox) / "test.sqlite3"
            self.addCleanup(get_settings.cache_clear)
            self.addCleanup(get_provider.cache_clear)
            self.addCleanup(get_service.cache_clear)
            get_settings.cache_clear()
            get_provider.cache_clear()
            get_service.cache_clear()
            from unittest.mock import patch
            with patch.object(Settings, "load", return_value=Settings(db, "mock", "")):
                tx = {"tx_type": "expense", "amount": 10, "category": "Транспорт"}
                self.assertEqual(self.client.post("/api/transaction", json=tx).status_code, 200)
                for _ in range(2):
                    self.assertEqual(self.suggest("Квиток на автобус").status_code, 200)
                with closing(sqlite3.connect(db)) as connection:
                    self.assertEqual(connection.execute("SELECT COUNT(*) FROM ledger").fetchone()[0], 1)


class DeadlineTest(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_is_controlled(self):
        async def late_response(**kwargs):
            await asyncio.sleep(1)

        adapter = GeminiProvider.__new__(GeminiProvider)
        adapter.settings = SimpleNamespace(model="test", deadline=0.01)
        adapter.client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(
            generate_content=late_response
        )))
        with self.assertRaises(AdviceUnavailable):
            await adapter.classify("Квиток на автобус")
