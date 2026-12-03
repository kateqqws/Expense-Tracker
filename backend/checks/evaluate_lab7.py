"""Run the Lab 7 control cases against a local server with its own test database."""

import argparse
import json
from datetime import datetime
from math import isfinite
from pathlib import Path
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

CHECKS_DIR = Path(__file__).resolve().parent


def post_json(url, payload):
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    started = perf_counter()
    try:
        with urlopen(request, timeout=18) as response:
            status, data = response.status, json.load(response)
    except HTTPError as error:
        error.close()
        status, data = error.code, {}
    except (URLError, TimeoutError, ValueError) as error:
        status, data = type(error).__name__, {}
    return status, data, round((perf_counter() - started) * 1000)


def cell(value):
    return str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def category_checks(base_url, pause):
    cases = json.loads((CHECKS_DIR / "category_examples.json").read_text(encoding="utf-8"))
    cases.extend([
        {"description": "", "expected": "HTTP 422"},
        {"description": "12345", "expected": "HTTP 422"},
    ])
    for number, case in enumerate(cases, start=1):
        if number > 1 and pause:
            sleep(pause)
        expected = case["expected"]
        invalid = expected == "HTTP 422"
        if invalid:
            group = "Некоректний"
        elif expected is None:
            group = "Граничний"
        else:
            group = "Типовий"
        status, body, elapsed = post_json(
            f"{base_url}/api/category/suggest", {"description": case["description"]}
        )
        expected_status = 422 if invalid else 200
        if status == 200 and isinstance(body, dict) and "category" in body:
            actual = body["category"]
        elif status == 200:
            actual = "Відсутнє поле category"
        else:
            actual = f"HTTP {status}" if isinstance(status, int) else status
        verdict = "OK" if status == expected_status and actual == expected else (
            "ERROR" if status != expected_status or actual == "Відсутнє поле category" else "FAIL"
        )
        description = case["description"] or "(порожній рядок)"
        row = (f"C{number:02}", group, description, expected, actual, elapsed, verdict)
        yield group, verdict, row


def advice_checks(base_url, pause):
    cases = [
        ("income", 500, "Зарплата", "Навчальне поповнення", 500, 0),
        ("expense", 50, "Продукти", "Хліб і молоко", 500, 50),
        ("expense", 100, "Транспорт", "Тестова поїздка", 500, 150),
        ("expense", 200, "Житло", "Тестова комунальна оплата", 500, 350),
        ("expense", 200, "Розваги", "Квиток у кіно", 500, 550),
    ]
    for number, (kind, amount, category, comment, income, expense) in enumerate(cases, start=1):
        if pause:
            sleep(pause)
        status, body, elapsed = post_json(f"{base_url}/api/transaction", {
            "tx_type": kind, "amount": amount, "category": category, "comment": comment,
        })
        if not isinstance(body, dict):
            body = {}
        balance = income - expense
        figures = (body.get("total_income"), body.get("total_expense"), body.get("monthly_balance"))
        daily = body.get("daily_limit")
        advice = body.get("ai_advice")
        valid_daily = type(daily) in (int, float) and isfinite(daily) and daily >= 0
        ready = body.get("ai_ready") is True and isinstance(advice, str) and bool(advice.strip())
        correct = (figures == (income, expense, balance) and valid_daily
                   and (balance > 0 or daily == 0))
        verdict = "OK" if status == 200 and correct and ready else (
            "ERROR" if status != 200 or not ready else "FAIL"
        )
        expected = f"Дохід {income}, витрати {expense}, баланс {balance}; порада"
        if status == 200:
            actual = f"Дохід {figures[0]}, витрати {figures[1]}, баланс {figures[2]}, ліміт {daily}. {advice or 'Поради немає'}"
        else:
            actual = f"HTTP {status}" if isinstance(status, int) else status
        name = "Дохід" if kind == "income" else "Витрата"
        yield verdict, (
            f"A{number:02}", f"{name} {amount} грн, {category}. {comment}", expected,
            actual, elapsed, verdict,
        )


def row_text(values):
    return "| " + " | ".join(cell(value) if value is not None else "null" for value in values) + " |"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("mock", "gemini"))
    parser.add_argument("--pause", type=int, default=5, help="Seconds between requests")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--test-db", action="store_true", required=True,
                        help="Confirm server uses a fresh, separate test database")
    args = parser.parse_args()
    if args.pause < 0:
        parser.error("--pause must be zero or greater")
    base_url = "http://127.0.0.1:8000"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as report:
        def log(line=""):
            print(line, flush=True)
            print(line, file=report, flush=True)

        log("# Лабораторна №7. Контрольні приклади AI")
        log()
        log(f"- Час локального запуску — {datetime.now().astimezone().isoformat(timespec='seconds')}")
        log(f"- Режим, заданий оператором — {args.mode}. Пауза — {args.pause} с.")
        log("- Для Gemini у конфігурації проєкту вибрано gemini-3.1-flash-lite.")
        log()
        log("## Підбір категорії")
        log()
        log("| ID | Група | Вхід | Очікуваний результат | Фактичний результат | Час, мс | Статус |")
        log("|---|---|---|---|---|---:|---|")
        groups = {"Типовий": 0, "Граничний": 0, "Некоректний": 0}
        errors = 0
        for group, verdict, values in category_checks(base_url, args.pause):
            log(row_text(values))
            groups[group] += verdict == "OK"
            errors += verdict == "ERROR"
        log()
        log("## Попередня функція. Порада і підсумки")
        log()
        log("| ID | Вхід | Очікуваний результат | Фактичний результат | Час, мс | Статус |")
        log("|---|---|---|---|---:|---|")
        correct_advice = 0
        for verdict, values in advice_checks(base_url, args.pause):
            log(row_text(values))
            correct_advice += verdict == "OK"
        log()
        categories = groups["Типовий"]
        abstentions = groups["Граничний"]
        rejected = groups["Некоректний"]
        log(f"Категорії — {categories}/10. Відмови — {abstentions}/3. "
            f"Валідація — {rejected}/2. Технічні збої класифікації — {errors}.")
        log(f"Автоматична перевірка балансу та наявності поради — {correct_advice}/5.")
        log("Релевантність порад потрібно оцінити вручну за критеріями у звіті.")
        passed = (categories >= 8 and abstentions >= 2 and rejected == 2
                  and errors == 0 and correct_advice == 5)
        log(f"Підсумок автоматичної перевірки — {'PASS' if passed else 'FAIL'}.")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
