import asyncio
from dataclasses import replace
from uuid import uuid4

from .domain import AdviceProvider, AdviceUnavailable, InvalidCategory, Transaction
from .ledger import Ledger


class ExpenseService:
    def __init__(self, ledger: Ledger, provider: AdviceProvider):
        self.ledger = ledger
        self.provider = provider

    async def submit(self, tx: Transaction):
        if not tx.category.strip():
            raise InvalidCategory()
        key = str(tx.request_id or uuid4())
        snapshot = await asyncio.to_thread(self.ledger.record_once, key, tx)
        if snapshot.advice:
            return snapshot
        try:
            advice = (await self.provider.generate(tx, snapshot)).strip()
        except AdviceUnavailable:
            return snapshot
        if advice:
            saved = await asyncio.to_thread(self.ledger.save_advice, key, advice)
            return replace(snapshot, advice=saved)
        return snapshot

    async def lookup(self, key):
        return await asyncio.to_thread(self.ledger.get, str(key))
