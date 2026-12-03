from functools import lru_cache
from uuid import UUID

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from expense.category import CategoryService, InvalidCategoryResult, InvalidDescription
from expense.config import Settings
from expense.domain import AdviceUnavailable, InvalidCategory, RequestConflict, Transaction, UnknownTransaction
from expense.ledger import Ledger
from expense.providers import GeminiProvider, MockProvider
from expense.schemas import CategoryIn, CategoryOut, SummaryOut, TransactionIn, to_response
from expense.service import ExpenseService

app = FastAPI(title="Expense Tracker AI API")


@lru_cache
def get_settings():
    return Settings.load()


@lru_cache
def get_provider():
    settings = get_settings()
    if settings.provider == "gemini":
        return GeminiProvider(settings)
    if settings.provider == "mock":
        return MockProvider()
    raise ValueError("AI_PROVIDER має бути gemini або mock")


@lru_cache
def get_service():
    return ExpenseService(Ledger(get_settings().db), get_provider())


def get_category_service(provider=Depends(get_provider)):
    return CategoryService(provider)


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


@app.exception_handler(InvalidDescription)
async def invalid_description(request, exc):
    return JSONResponse({"detail": "Введіть опис із літерами довжиною від 3 до 160 символів."}, status_code=422)


@app.exception_handler(InvalidCategoryResult)
async def invalid_category_result(request, exc):
    return JSONResponse({"detail": "Модель повернула категорію в невідомому форматі."}, status_code=502)


@app.exception_handler(AdviceUnavailable)
async def unavailable_provider(request, exc):
    return JSONResponse({"detail": "AI тимчасово недоступний. Спробуйте ще раз."}, status_code=503)


@app.post("/api/category/suggest", response_model=CategoryOut)
async def suggest_category(
    data: CategoryIn, service: CategoryService = Depends(get_category_service)
):
    return CategoryOut(category=await service.suggest(data.description))
