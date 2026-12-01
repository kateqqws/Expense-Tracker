from functools import lru_cache
from uuid import UUID

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from expense.config import Settings
from expense.domain import InvalidCategory, RequestConflict, Transaction, UnknownTransaction
from expense.ledger import Ledger
from expense.providers import GeminiProvider, MockProvider
from expense.schemas import SummaryOut, TransactionIn, to_response
from expense.service import ExpenseService

app = FastAPI(title="Expense Tracker AI API")


@lru_cache
def get_service():
    settings = Settings.load()
    if settings.provider == "gemini":
        provider = GeminiProvider(settings)
    elif settings.provider == "mock":
        provider = MockProvider()
    else:
        raise ValueError("AI_PROVIDER має бути gemini або mock")
    return ExpenseService(Ledger(settings.db), provider)


@app.exception_handler(InvalidCategory)
async def invalid_category(request, exc):
    return JSONResponse({"detail": "Категорія не може бути порожньою"}, status_code=400)


@app.exception_handler(RequestConflict)
async def conflict(request, exc):
    return JSONResponse({"detail": "Цей ідентифікатор належить іншій операції."}, status_code=409)


@app.exception_handler(UnknownTransaction)
async def missing(request, exc):
    return JSONResponse({"detail": "Операцію не знайдено."}, status_code=404)


@app.post("/api/transaction", response_model=SummaryOut)
async def add_transaction(tx: TransactionIn, service: ExpenseService = Depends(get_service)):
    return to_response(await service.submit(Transaction(**tx.model_dump())))


@app.get("/api/transaction/{request_id}", response_model=SummaryOut)
async def get_transaction(request_id: UUID, service: ExpenseService = Depends(get_service)):
    return to_response(await service.lookup(request_id))
