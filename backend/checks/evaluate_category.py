import argparse
import json
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("mock", "gemini"))
    parser.add_argument("--pause", type=int, default=0, help="Seconds between consecutive requests")
    args = parser.parse_args()
    if args.pause < 0:
        parser.error("--pause must be zero or a positive number of seconds")
    fixtures = Path(__file__).with_name("category_examples.json")
    examples = json.loads(fixtures.read_text(encoding="utf-8"))
    correct = abstained = errors = 0
    print(f"Server mode (as configured by operator): {args.mode}")
    print(f"Pause between requests: {args.pause}s")
    for index, example in enumerate(examples, start=1):
        if index > 1 and args.pause:
            sleep(args.pause)
        request = Request(
            "http://127.0.0.1:8000/api/category/suggest",
            data=json.dumps({"description": example["description"]}).encode(),
            headers={"Content-Type": "application/json"},
        )
        expected = example["expected"]
        try:
            with urlopen(request, timeout=17) as response:
                actual = json.load(response)["category"]
        except (URLError, TimeoutError, ValueError, KeyError) as error:
            errors += 1
            detail = error.code if isinstance(error, HTTPError) else type(error).__name__
            print(f"{index:02} ERROR {detail}  expected={expected}  {example['description']}")
            continue
        match = actual == expected
        print(f"{index:02} {'OK' if match else 'FAIL'}  expected={expected} actual={actual}  {example['description']}")
        if match and expected is None:
            abstained += 1
        if match and expected is not None:
            correct += 1

    print(f"Correct categories: {correct}/10. Correct abstentions: {abstained}/3. Errors: {errors}.")
    passed = correct >= 8 and abstained >= 2 and errors == 0
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
