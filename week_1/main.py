from __future__ import annotations
from typing import TypeAlias, Any, Final, List, Callable, Dict, Optional
from pathlib import Path
from csv import DictReader
import sys


ExpenseDictType: TypeAlias = Dict[str, Any]

Cwd: Final[Path] = Path(__file__).resolve().parent
ExpensesCsvPath: Final[Path] = Cwd / "data" / "expenses.csv"

MENU: Final[str] = (
    "\n1) Show all  \n2) Totals by category  \n3) Biggest expense\n4) Totals by month  \n5) Quit"
)


class ExpenseHelper:
    def load_expenses(
        self,
        target: Optional[Path] = None,
    ) -> List[ExpenseDictType]:
        """
        Read the CSV and return a list of dicts with amount as float.
        """
        path: Path = target or ExpensesCsvPath
        expenses: List[ExpenseDictType] = []

        with open(path, newline="", encoding="utf-8") as file:
            for row in DictReader(file):
                try:
                    row["amount"] = float(row["amount"])
                except (ValueError, TypeError) as e:
                    print(f"Error :: {e} :: Skipping row {row}", file=sys.stderr)
                    continue
                else:
                    expenses.append(row)

        return expenses

    def calc_total_spent(self, expenses: List[ExpenseDictType]) -> float:
        return sum(e["amount"] for e in expenses)

    def get_group_total(
        self,
        expenses: List[ExpenseDictType],
        func: Callable[[ExpenseDictType], str],
    ) -> Dict[str, float]:
        """
        Group expenses by whatever `func` returns for each row and sum the amounts.
        """
        total: Dict[str, float] = {}
        for e in expenses:
            key = func(e)
            total[key] = total.get(key, 0) + e["amount"]
        return total

    def get_category_totals(self, expenses: List[ExpenseDictType]) -> Dict[str, float]:
        return self.get_group_total(expenses, lambda e: e["category"])

    def get_month_totals(self, expenses: List[ExpenseDictType]) -> Dict[str, float]:
        return self.get_group_total(expenses, lambda e: e["date"][:7])

    def get_biggest_expense(self, expenses: List[ExpenseDictType]) -> ExpenseDictType:
        return max(expenses, key=lambda e: e["amount"])

    # ---------- printing ----------

    def print_all(self, expenses: List[ExpenseDictType]) -> None:
        print(f"\n{'Date':<12} {'Category':<14} {'Description':<20} {'Amount':>8}")
        print("-" * 57)
        for e in expenses:
            print(
                f"{e['date']:<12} {e['category']:<14} "
                f"{e['description']:<20} {e['amount']:>8.2f}"
            )
        print("-" * 57)
        print(f"{'TOTAL':<47} {self.calc_total_spent(expenses):>8.2f}")

    def print_totals(
        self,
        totals: Dict[str, float],
        heading: str,
    ) -> None:
        print(f"\n{heading}")
        print("-" * 24)
        for name, amount in sorted(totals.items()):
            print(f"{name:<14} {amount:>8.2f}")
        print("-" * 24)
        print(f"{'TOTAL':<14} {sum(totals.values()):>8.2f}")

    def print_biggest(self, expenses: List[ExpenseDictType]) -> None:
        e = self.get_biggest_expense(expenses)
        print(
            f"\nBiggest expense: {e['description']} ({e['category']}) "
            f"on {e['date']} - {e['amount']:.2f}"
        )


def main() -> None:
    helper = ExpenseHelper()

    try:
        expenses = helper.load_expenses()
    except FileNotFoundError:
        print(f"Could not find {ExpensesCsvPath}", file=sys.stderr)
        return

    if not expenses:
        print("No expenses found.")
        return

    while True:
        print(MENU)
        choice = input("Choose: ").strip()

        if choice == "1":
            helper.print_all(expenses)
        elif choice == "2":
            helper.print_totals(helper.get_category_totals(expenses), "Totals by category")
        elif choice == "3":
            helper.print_biggest(expenses)
        elif choice == "4":
            helper.print_totals(helper.get_month_totals(expenses), "Totals by month")
        elif choice == "5":
            print("Bye!")
            break
        else:
            print("Invalid choice, enter 1-5.")


if __name__ == "__main__":
    main()