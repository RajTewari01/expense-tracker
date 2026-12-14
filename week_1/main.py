"""Expense tracker: reads data/expenses.csv and prints totals in the terminal."""
from __future__ import annotations

import sys
from csv import DictReader
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

Expense = Dict[str, Any]

BASE_DIR = Path(__file__).resolve().parent
EXPENSES_CSV_PATH = BASE_DIR / "data" / "expenses.csv"

MENU = (
    "\n1) Show all"
    "\n2) Totals by category"
    "\n3) Biggest expense"
    "\n4) Totals by month"
    "\n5) Quit"
)


def load_expenses(path: Optional[Path] = None) -> List[Expense]:
    """Read the CSV and return a list of dicts with amount as float."""
    path = path or EXPENSES_CSV_PATH
    expenses: List[Expense] = []

    with open(path, newline="", encoding="utf-8") as file:
        for row in DictReader(file):
            try:
                row["amount"] = float(row["amount"])
            except (ValueError, TypeError, KeyError) as e:
                print(f"Error :: {e!r} :: skipping row {row}", file=sys.stderr)
                continue
            expenses.append(row)

    return expenses


def total_spent(expenses: List[Expense]) -> float:
    """Sum of every amount."""
    return sum(e["amount"] for e in expenses)


def group_totals(
    expenses: List[Expense], key_func: Callable[[Expense], str]
) -> Dict[str, float]:
    """Group expenses by whatever key_func returns for each row and sum the amounts."""
    totals: Dict[str, float] = {}
    for e in expenses:
        key = key_func(e)
        totals[key] = totals.get(key, 0) + e["amount"]
    return totals


def totals_by_category(expenses: List[Expense]) -> Dict[str, float]:
    return group_totals(expenses, lambda e: e["category"])


def totals_by_month(expenses: List[Expense]) -> Dict[str, float]:
    return group_totals(expenses, lambda e: e["date"][:7])


def biggest_expense(expenses: List[Expense]) -> Expense:
    """The single row with the largest amount."""
    return max(expenses, key=lambda e: e["amount"])


def print_all(expenses: List[Expense]) -> None:
    print(f"\n{'Date':<12} {'Category':<14} {'Description':<20} {'Amount':>8}")
    print("-" * 57)
    for e in expenses:
        print(
            f"{e['date']:<12} {e['category']:<14} "
            f"{e['description']:<20} {e['amount']:>8.2f}"
        )
    print("-" * 57)
    print(f"{'TOTAL':<47} {total_spent(expenses):>8.2f}")


def print_totals(totals: Dict[str, float], expenses: List[Expense], heading: str) -> None:
    """Print grouped totals; the footer is computed separately from the groups."""
    print(f"\n{heading}")
    print("-" * 24)
    for name, amount in sorted(totals.items()):
        print(f"{name:<14} {amount:>8.2f}")
    print("-" * 24)
    print(f"{'TOTAL':<14} {total_spent(expenses):>8.2f}")


def print_biggest(expenses: List[Expense]) -> None:
    e = biggest_expense(expenses)
    print(
        f"\nBiggest expense: {e['description']} ({e['category']}) "
        f"on {e['date']} - {e['amount']:.2f}"
    )


def main() -> None:
    try:
        expenses = load_expenses()
    except FileNotFoundError:
        print(f"Could not find {EXPENSES_CSV_PATH}", file=sys.stderr)
        return

    if not expenses:
        print("No expenses found.")
        return

    while True:
        print(MENU)
        try:
            choice = input("Choose: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if choice == "1":
            print_all(expenses)
        elif choice == "2":
            print_totals(totals_by_category(expenses), expenses, "Totals by category")
        elif choice == "3":
            print_biggest(expenses)
        elif choice == "4":
            print_totals(totals_by_month(expenses), expenses, "Totals by month")
        elif choice == "5":
            print("Bye!")
            break
        else:
            print("Invalid choice, enter 1-5.")


if __name__ == "__main__":
    main()