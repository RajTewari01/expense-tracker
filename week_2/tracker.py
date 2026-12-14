"""Data model and logic: Expense, ExpenseTracker and the cleaning/validation helpers."""
from __future__ import annotations

import math
from datetime import datetime
from string import capwords
from typing import Any, Callable, Dict, Final, Iterable, List, NamedTuple, Optional, Tuple

DATE_FORMAT: Final[str] = "%Y-%m-%d"


# ---------- cleaning and validation ----------
# Every parser takes raw text and returns a clean value, or raises ValueError
# with a readable reason. The CSV loader and the "Add expense" prompt both use them.


def clip(text: str, width: int) -> str:
    """Shorten text so it fits a fixed-width column."""
    return text if len(text) <= width else text[: width - 3] + "..."


def clean_text(value: Optional[str], field: str) -> str:
    """Strip, collapse repeated spaces, reject empty values."""
    text = " ".join((value or "").split())
    if not text:
        raise ValueError(f"{field} is empty")
    return text


def parse_category(value: Optional[str]) -> str:
    # capwords instead of .title() so "kid's stuff" becomes "Kid's Stuff", not "Kid'S Stuff"
    return capwords(clean_text(value, "category"))


def parse_description(value: Optional[str]) -> str:
    return clean_text(value, "description")


def parse_date(value: Optional[str]) -> str:
    """Return the date as YYYY-MM-DD, so date[:7] is always a valid month."""
    text = clean_text(value, "date")
    try:
        return datetime.strptime(text, DATE_FORMAT).strftime(DATE_FORMAT)
    except ValueError:
        raise ValueError(f"date must be YYYY-MM-DD, got {text!r}") from None


def parse_amount(value: Optional[str]) -> float:
    """Positive number, rounded to the cent. Rejects blanks, text, nan and inf."""
    text = clean_text(value, "amount")
    try:
        amount = round(float(text), 2)
    except ValueError:
        raise ValueError(f"amount must be a number, got {text!r}") from None
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError(f"amount must be a positive number, got {text!r}")
    return amount


# ---------- models ----------


class Expense:
    """One row of spending. Build from untrusted text with `Expense.from_raw`."""

    __slots__ = ("date", "category", "description", "amount")

    def __init__(self, date: str, category: str, description: str, amount: float) -> None:
        self.date = date
        self.category = category
        self.description = description
        self.amount = amount

    @classmethod
    def from_raw(
        cls,
        date: Optional[str],
        category: Optional[str],
        description: Optional[str],
        amount: Optional[str],
    ) -> Expense:
        """Clean and validate raw text. Raises ValueError with the reason."""
        return cls(
            parse_date(date),
            parse_category(category),
            parse_description(description),
            parse_amount(amount),
        )

    @property
    def month(self) -> str:
        return self.date[:7]

    def to_row(self) -> List[str]:
        return [self.date, self.category, self.description, f"{self.amount:.2f}"]

    def __str__(self) -> str:
        return (
            f"{self.date:<12} {clip(self.category, 14):<14} "
            f"{clip(self.description, 20):<20} {self.amount:>8.2f}"
        )

    def __repr__(self) -> str:
        return (
            f"Expense({self.date!r}, {self.category!r}, "
            f"{self.description!r}, {self.amount!r})"
        )


class BudgetLine(NamedTuple):
    """Spending in one category for one month, next to that category's budget."""

    month: str
    category: str
    spent: float
    budget: float

    @property
    def over(self) -> float:
        return max(0.0, round(self.spent - self.budget, 2))


class ExpenseTracker:
    """Holds the expenses and monthly budgets, and does all the calculations."""

    def __init__(
        self,
        expenses: Optional[Iterable[Expense]] = None,
        budgets: Optional[Dict[str, float]] = None,
    ) -> None:
        self.expenses: List[Expense] = list(expenses or [])
        self.budgets: Dict[str, float] = dict(budgets or {})

    def __len__(self) -> int:
        return len(self.expenses)

    def add(self, expense: Expense) -> None:
        self.expenses.append(expense)

    # ---------- totals ----------

    @staticmethod
    def total_of(expenses: Iterable[Expense]) -> float:
        return sum(e.amount for e in expenses)

    def total_spent(self) -> float:
        return self.total_of(self.expenses)

    def _group_totals(self, key_func: Callable[[Expense], str]) -> Dict[str, float]:
        """Group by whatever key_func returns for each expense and sum the amounts."""
        totals: Dict[str, float] = {}
        for e in self.expenses:
            key = key_func(e)
            totals[key] = totals.get(key, 0) + e.amount
        return totals

    def totals_by_category(self) -> Dict[str, float]:
        return self._group_totals(lambda e: e.category)

    def totals_by_month(self) -> Dict[str, float]:
        return self._group_totals(lambda e: e.month)

    def biggest_expense(self) -> Optional[Expense]:
        return max(self.expenses, key=lambda e: e.amount, default=None)

    def search(self, keyword: str) -> List[Expense]:
        """Expenses whose description contains keyword, ignoring case."""
        needle = keyword.strip().casefold()
        if not needle:
            return []
        return [e for e in self.expenses if needle in e.description.casefold()]

    # ---------- budgets (stretch goal) ----------

    def set_budget(self, category: str, amount: float) -> None:
        """Expects values that already went through parse_category / parse_amount."""
        self.budgets[category] = amount

    def budget_overrun(self, category: str, month: str) -> float:
        """How far a category is over its budget in a month (0.0 if under or no budget)."""
        budget = self.budgets.get(category)
        if budget is None:
            return 0.0
        spent = self.total_of(
            e for e in self.expenses if e.category == category and e.month == month
        )
        return max(0.0, round(spent - budget, 2))

    def budget_report(self) -> List[BudgetLine]:
        spent: Dict[Tuple[str, str], float] = {}
        for e in self.expenses:
            if e.category in self.budgets:
                key = (e.month, e.category)
                spent[key] = spent.get(key, 0) + e.amount
        return [
            BudgetLine(month, category, total, self.budgets[category])
            for (month, category), total in sorted(spent.items())
        ]

    # ---------- export ----------

    def category_report(self) -> Dict[str, Any]:
        return {
            "total_spent": round(self.total_spent(), 2),
            "expense_count": len(self),
            "category_totals": {
                category: round(total, 2)
                for category, total in sorted(self.totals_by_category().items())
            },
        }
