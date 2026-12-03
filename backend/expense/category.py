from enum import Enum
from typing import Protocol


class ExpenseCategory(str, Enum):
    GROCERIES = "groceries"
    TRANSPORT = "transport"
    HOUSING = "housing"
    ENTERTAINMENT = "entertainment"


class InvalidDescription(Exception):
    pass


class InvalidCategoryResult(Exception):
    pass


class CategoryProvider(Protocol):
    async def classify(self, description: str) -> str: ...


def prepare_description(description: str) -> str:
    normalized = " ".join(description.split())
    if not 3 <= len(normalized) <= 160 or not any(char.isalpha() for char in normalized):
        raise InvalidDescription()
    return normalized


def parse_category(output: str) -> ExpenseCategory | None:
    code = output.strip().lower()
    if code in ("", "unknown"):
        return None
    try:
        return ExpenseCategory(code)
    except ValueError as error:
        raise InvalidCategoryResult() from error


class CategoryService:
    def __init__(self, provider: CategoryProvider):
        self.provider = provider

    async def suggest(self, description: str) -> ExpenseCategory | None:
        return parse_category(await self.provider.classify(prepare_description(description)))
