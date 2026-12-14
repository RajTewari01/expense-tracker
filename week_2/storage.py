"""File reading and writing: the expenses CSV, report.json and budgets.json."""
from __future__ import annotations

import json
import sys
from csv import DictReader, writer
from pathlib import Path
from typing import Any, Dict, Final, List, Optional, Tuple

from tracker import Expense, parse_amount, parse_category

BASE_DIR: Final[Path] = Path(__file__).resolve().parent
EXPENSES_CSV_PATH: Final[Path] = BASE_DIR / "data" / "expenses.csv"
BUDGETS_JSON_PATH: Final[Path] = BASE_DIR / "data" / "budgets.json"
REPORT_JSON_PATH: Final[Path] = BASE_DIR / "report.json"

FIELDNAMES: Final[List[str]] = ["date", "category", "description", "amount"]


def load_expenses(path: Optional[Path] = None) -> Tuple[List[Expense], int]:
    """Read the CSV. Returns (expenses, number of skipped rows).

    Rows that fail validation are reported on stderr and skipped. A missing or
    empty file gives an empty list. Raises ValueError if a required column is missing.
    """
    path = path or EXPENSES_CSV_PATH
    expenses: List[Expense] = []
    skipped = 0

    if not path.exists():
        return expenses, skipped

    # utf-8-sig so a BOM from Excel doesn't end up in the first column name
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = DictReader(file)
        if reader.fieldnames is None:
            return expenses, skipped

        reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]
        missing = [name for name in FIELDNAMES if name not in reader.fieldnames]
        if missing:
            raise ValueError(f"{path.name} is missing column(s): {', '.join(missing)}")

        for row in reader:
            try:
                expenses.append(
                    Expense.from_raw(
                        row.get("date"),
                        row.get("category"),
                        row.get("description"),
                        row.get("amount"),
                    )
                )
            except ValueError as e:
                skipped += 1
                print(f"Error :: {e} :: Skipping line {reader.line_num}", file=sys.stderr)

    return expenses, skipped


def _ends_without_newline(path: Path) -> bool:
    with open(path, "rb") as file:
        file.seek(0, 2)
        if file.tell() == 0:
            return False
        file.seek(-1, 2)
        return file.read(1) not in (b"\n", b"\r")


def append_expense(expense: Expense, path: Optional[Path] = None) -> None:
    """Append one row to the CSV, creating the file and header if needed."""
    path = path or EXPENSES_CSV_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    is_new = not path.exists() or path.stat().st_size == 0
    needs_newline = not is_new and _ends_without_newline(path)

    with open(path, "a", newline="", encoding="utf-8") as file:
        if needs_newline:
            file.write("\n")
        out = writer(file, lineterminator="\n")
        if is_new:
            out.writerow(FIELDNAMES)
        out.writerow(expense.to_row())


def write_report(report: Dict[str, Any], path: Optional[Path] = None) -> Path:
    path = path or REPORT_JSON_PATH
    with open(path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)
        file.write("\n")
    return path


def load_budgets(path: Optional[Path] = None) -> Dict[str, float]:
    """Read {category: monthly budget}. Bad entries are reported and ignored."""
    path = path or BUDGETS_JSON_PATH
    if not path.exists():
        return {}

    try:
        with open(path, encoding="utf-8") as file:
            raw = json.load(file)
        if not isinstance(raw, dict):
            raise ValueError("expected a JSON object of category: amount")
    except (ValueError, OSError) as e:
        print(f"Error :: {e} :: Ignoring {path.name}", file=sys.stderr)
        return {}

    budgets: Dict[str, float] = {}
    for category, amount in raw.items():
        try:
            budgets[parse_category(category)] = parse_amount(str(amount))
        except ValueError as e:
            print(f"Error :: {e} :: Skipping budget {category!r}", file=sys.stderr)
    return budgets


def save_budgets(budgets: Dict[str, float], path: Optional[Path] = None) -> None:
    path = path or BUDGETS_JSON_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(dict(sorted(budgets.items())), file, indent=2, ensure_ascii=False)
        file.write("\n")
