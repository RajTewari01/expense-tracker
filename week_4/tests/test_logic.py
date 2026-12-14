"""Core logic: cleaning, totals, month filter, adding, importing. No web app involved."""
from __future__ import annotations

from pathlib import Path

import pytest

import db
from models import Expense, parse_amount, parse_date, parse_month, validate_expense
from tracker import ExpenseTracker


# ---------- cleaning ----------


def test_bad_rows_are_skipped_and_counted(tracker: ExpenseTracker, sample_csv: Path) -> None:
    result = tracker.import_csv(sample_csv)

    assert result.inserted == 5
    assert len(result.skipped) == 3
    assert any("amount is empty" in message for message in result.skipped)
    assert any("got 'abc'" in message for message in result.skipped)
    assert tracker.count() == 5


def test_messy_row_is_cleaned_not_rejected() -> None:
    expense = Expense.from_raw("2025-4-1", "  fOOD ", "  Street   snacks ", " 7.50 ")

    assert expense.date == "2025-04-01"
    assert expense.category == "Food"
    assert expense.description == "Street snacks"
    assert expense.amount == 7.5
    assert expense.month == "2025-04"


@pytest.mark.parametrize("bad", ["", "   ", "abc", "nan", "inf", "-5", "0", "0.001"])
def test_invalid_amounts_are_rejected(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_amount(bad)


@pytest.mark.parametrize("bad", ["", "2025-02-30", "30/04/2025", "2025-13-01", "1850-01-01"])
def test_invalid_dates_are_rejected(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_date(bad)


def test_form_validation_reports_every_problem_at_once() -> None:
    expense, errors = validate_expense(
        {"date": "nope", "category": "", "description": "Lunch", "amount": "abc"}
    )

    assert expense is None
    assert set(errors) == {"date", "category", "amount"}
    assert errors["amount"].startswith("Amount must be a number")


# ---------- totals ----------


def test_category_totals_and_grand_total_agree(loaded: ExpenseTracker) -> None:
    totals = loaded.totals_by_category()

    assert totals == pytest.approx({"Food": 104.80, "Shopping": 89.99, "Transport": 30.00})
    # the grand total is its own query, so this really compares two calculations
    assert loaded.total_spent() == pytest.approx(sum(totals.values()))
    assert loaded.total_spent() == pytest.approx(224.79)


def test_totals_by_month(loaded: ExpenseTracker) -> None:
    assert loaded.totals_by_month() == pytest.approx({"2025-03": 165.19, "2025-04": 59.60})


# ---------- month filter ----------


def test_month_filter_limits_every_view(loaded: ExpenseTracker) -> None:
    march = loaded.expenses("2025-03")

    assert [e.description for e in march] == ["Groceries", "Bus pass", "New headphones"]
    assert all(e.month == "2025-03" for e in march)
    assert loaded.total_spent("2025-03") == pytest.approx(165.19)
    assert loaded.totals_by_category("2025-04") == pytest.approx({"Food": 59.60})
    assert loaded.expenses("2024-01") == []
    assert loaded.total_spent("2024-01") == 0


def test_month_parsing_normalises_and_rejects() -> None:
    assert parse_month("2025-3") == "2025-03"
    for bad in ("march", "2025-13", "2025/03", ""):
        with pytest.raises(ValueError):
            parse_month(bad)


def test_newest_first_ordering(loaded: ExpenseTracker) -> None:
    dates = [e.date for e in loaded.expenses(newest_first=True)]
    assert dates == sorted(dates, reverse=True)


# ---------- adding ----------


def test_added_expense_gets_an_id_and_survives_reconnecting(tmp_path: Path) -> None:
    path = tmp_path / "persist.db"
    first = db.connect(path)
    saved = ExpenseTracker(first).add(Expense.from_raw("2025-05-01", "Food", "Lunch", "8.50"))
    first.close()

    assert saved.id == 1

    second = db.connect(path)  # a new connection, like restarting the program
    stored = ExpenseTracker(second).expenses()
    second.close()
    assert [(e.id, e.description, e.amount) for e in stored] == [(1, "Lunch", 8.5)]


def test_sql_injection_text_is_stored_as_plain_text(tracker: ExpenseTracker) -> None:
    nasty = "x'); DROP TABLE expenses;--"
    tracker.add(Expense.from_raw("2025-05-01", "Food", nasty, "1"))

    assert tracker.count() == 1
    assert tracker.expenses()[0].description == nasty


# ---------- import, search, delete, budgets ----------


def test_importing_the_same_file_twice_adds_nothing(tracker: ExpenseTracker, sample_csv: Path) -> None:
    tracker.import_csv(sample_csv)
    again = tracker.import_csv(sample_csv)

    assert (again.inserted, again.duplicates) == (0, 5)
    assert tracker.count() == 5


def test_identical_rows_inside_one_file_are_both_kept(tracker: ExpenseTracker, tmp_path: Path) -> None:
    path = tmp_path / "coffee.csv"
    path.write_text(
        "date,category,description,amount\n2025-05-01,Food,Coffee,3\n2025-05-01,Food,Coffee,3\n",
        encoding="utf-8",
    )

    assert tracker.import_csv(path).inserted == 2
    assert tracker.import_csv(path).inserted == 0


def test_import_rejects_missing_file_and_missing_columns(tracker: ExpenseTracker, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        tracker.import_csv(tmp_path / "nope.csv")

    bad = tmp_path / "bad.csv"
    bad.write_text("date,category,amount\n2025-01-01,Food,5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="description"):
        tracker.import_csv(bad)


def test_search_ignores_case_and_treats_wildcards_literally(loaded: ExpenseTracker) -> None:
    assert [e.description for e in loaded.search("HEADPHONES")] == ["New headphones"]
    assert loaded.search("%") == []
    assert loaded.search("_") == []
    assert loaded.search("   ") == []


def test_delete(loaded: ExpenseTracker) -> None:
    first = loaded.expenses()[0]

    assert loaded.delete(first.id) is True
    assert loaded.delete(first.id) is False
    assert loaded.count() == 4


def test_budget_overrun_is_per_category_and_month(loaded: ExpenseTracker) -> None:
    loaded.set_budget("Food", 50.0)

    assert loaded.budget_overrun("Food", "2025-03") == 0.0  # 45.20 spent
    assert loaded.budget_overrun("Food", "2025-04") == pytest.approx(9.60)  # 59.60 spent
    assert loaded.budget_overrun("Transport", "2025-03") == 0.0  # no budget set
    over = [line for line in loaded.budget_report() if line.over]
    assert [(line.month, line.category) for line in over] == [("2025-04", "Food")]
