"""Plain files: reading and writing CSV, and writing report.json. The database lives in db.py."""
from __future__ import annotations

import json
from csv import DictReader, Error as CsvError, writer
from pathlib import Path
from typing import Final, Iterable, List, NamedTuple, Optional, TextIO

from models import Expense, PathLike, ReportType

BASE_DIR: Final[Path] = Path(__file__).resolve().parent
REPORT_JSON_PATH: Final[Path] = BASE_DIR / "report.json"

FIELDNAMES: Final[List[str]] = ["date", "category", "description", "amount"]


class LoadResult(NamedTuple):
    expenses: List[Expense]
    skipped: List[str]  # one message per rejected row, e.g. "line 21: amount is empty"


def read_csv(path: PathLike) -> LoadResult:
    """Read and clean a CSV of expenses. Invalid rows are skipped and listed in `skipped`.

    Raises FileNotFoundError if the file doesn't exist and ValueError if it isn't a
    usable CSV (folder, binary file, missing columns).
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"file not found: {path}")
    if path.is_dir():
        raise ValueError(f"{path} is a folder, not a CSV file")

    expenses: List[Expense] = []
    skipped: List[str] = []

    try:
        # utf-8-sig so a BOM from Excel doesn't end up in the first column name
        with open(path, newline="", encoding="utf-8-sig") as file:
            reader = DictReader(file)
            if reader.fieldnames is None:
                return LoadResult(expenses, skipped)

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
                    skipped.append(f"line {reader.line_num}: {e}")
    except UnicodeDecodeError:
        raise ValueError(f"{path.name} is not a UTF-8 text file") from None
    except CsvError as e:
        raise ValueError(f"{path.name} is not a valid CSV file ({e})") from None

    return LoadResult(expenses, skipped)


def write_rows(file: TextIO, expenses: Iterable[Expense]) -> None:
    """Header plus one row per expense, to any open text file (or StringIO)."""
    out = writer(file, lineterminator="\n")
    out.writerow(FIELDNAMES)
    for expense in expenses:
        out.writerow(expense.to_row())


def write_csv(expenses: Iterable[Expense], path: PathLike, overwrite: bool = False) -> Path:
    """Write expenses in the same format read_csv accepts, so an export can be re-imported."""
    path = Path(path)
    if path.exists() and not overwrite:
        raise FileExistsError(f"{path} already exists (use --force to overwrite)")

    with open(path, "w", newline="", encoding="utf-8") as file:
        write_rows(file, expenses)
    return path


def write_report(report: ReportType, path: Optional[PathLike] = None) -> Path:
    path = Path(path) if path else REPORT_JSON_PATH
    with open(path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)
        file.write("\n")
    return path
