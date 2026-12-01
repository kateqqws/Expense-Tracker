import asyncio
from .domain import AdviceUnavailable, Snapshot, Transaction


class MockProvider:
    async def generate(self, tx: Transaction, snapshot: Snapshot) -> str:
        return f"Тестова порада. Ваш денний ліміт — {snapshot.daily:.2f} грн."


class GeminiProvider:
    def __init__(self, settings):
        from google import genai
        if not settings.key:
            raise ValueError("Для режиму gemini задайте GEMINI_API_KEY.")
        self.settings = settings
        self.client = genai.Client(api_key=settings.key, http_options={
            "timeout": settings.http_timeout_ms, "retry_options": {"attempts": 1}})

    async def generate(self, tx: Transaction, snapshot: Snapshot) -> str:
        prompt = (f"Операція: {tx.tx_type}, {tx.amount} грн, категорія: {tx.category}. "
                  f"Коментар: {tx.comment}. Залишок: {snapshot.balance:.2f} грн. "
                  f"Денний ліміт: {snapshot.daily:.2f} грн. Дай одну коротку пораду українською.")
        try:
            response = await asyncio.wait_for(self.client.aio.models.generate_content(
                model=self.settings.model, contents=prompt), self.settings.deadline)
            return (response.text or "").strip()
        except Exception as exc:
            raise AdviceUnavailable() from exc
