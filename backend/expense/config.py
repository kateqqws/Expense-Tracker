from dataclasses import dataclass, field
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    db: Path
    provider: str
    key: str = field(repr=False)
    model: str = "gemini-3.1-flash-lite"
    deadline: float = 12
    http_timeout_ms: int = 20000

    @classmethod
    def load(cls):
        default_db = Path(__file__).resolve().parents[1] / "expense_ledger.sqlite3"
        return cls(Path(os.getenv("EXPENSE_DB", str(default_db))),
                   os.getenv("AI_PROVIDER", "gemini").lower(), os.getenv("GEMINI_API_KEY", ""))
