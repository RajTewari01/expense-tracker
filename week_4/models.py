"""Data models and the cleaning/validation helpers. No file or database code in here."""
from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from string import capwords
from typing import (
    Any, Callable, Dict, Final, List, Mapping, NamedTuple, Optional, Tuple, TypeAlias, Union,
)

DATE_FORMAT: Final[str] = "%Y-%m-%d"
MONTH_FORMAT: Final[str] = "%Y-%m"
MIN_YEAR: Final[int] = 1900
MAX_YEAR: Final[int] = 2100

# Shared aliases, imported by the other modules
PathLike: TypeAlias = Union[str, Path]
ExpenseKey: TypeAlias = Tuple[str, str, str, float]  # date, category, description, amount
Totals: TypeAlias = Dict[str, float]  # name -> amount
ReportType: TypeAlias = Dict[str, Any]
FormErrors: TypeAlias = Dict[str, str]  # field name -> message


# ---------- cleaning and validation ----------
# Every parser takes raw text and returns a clean value, or raises ValueError
# with a readable reason. CSV import, the add command and the menu all use them.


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
        parsed = datetime.strptime(text, DATE_FORMAT)
    except ValueError:
        raise ValueError(f"date must be YYYY-MM-DD, got {text!r}") from None
    if not MIN_YEAR <= parsed.year <= MAX_YEAR:
        raise ValueError(f"date must be between {MIN_YEAR} and {MAX_YEAR}, got {text!r}")
    return parsed.strftime(DATE_FORMAT)


def parse_month(value: Optional[str]) -> str:
    """Return the month as YYYY-MM."""
    text = clean_text(value, "month")
    try:
        parsed = datetime.strptime(text, MONTH_FORMAT)
    except ValueError:
        raise ValueError(f"month must be YYYY-MM, got {text!r}") from None
    if not MIN_YEAR <= parsed.year <= MAX_YEAR:
        raise ValueError(f"month must be between {MIN_YEAR} and {MAX_YEAR}, got {text!r}")
    return parsed.strftime(MONTH_FORMAT)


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
    """One row of spending. `id` is None until the expense is saved in the database.

    Build from untrusted text with `Expense.from_raw`.
    """

    __slots__ = ("date", "category", "description", "amount", "id")

    def __init__(
        self,
        date: str,
        category: str,
        description: str,
        amount: float,
        id: Optional[int] = None,
    ) -> None:
        self.date = date
        self.category = category
        self.description = description
        self.amount = amount
        self.id = id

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

    @property
    def key(self) -> ExpenseKey:
        """The fields that make two expenses 'the same' when importing."""
        return (self.date, self.category, self.description, self.amount)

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
            f"{self.description!r}, {self.amount!r}, id={self.id!r})"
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


def validate_expense(raw: Mapping[str, Optional[str]]) -> Tuple[Optional[Expense], FormErrors]:
    """Validate a whole form at once, so every problem can be shown together.

    Returns (expense, {}) when all fields are valid, otherwise (None, {field: message}).
    """
    parsers: Dict[str, Callable[[Optional[str]], Any]] = {
        "date": parse_date,
        "category": parse_category,
        "description": parse_description,
        "amount": parse_amount,
    }
    values: Dict[str, Any] = {}
    errors: FormErrors = {}
    for name, parser in parsers.items():
        try:
            values[name] = parser(raw.get(name))
        except ValueError as e:
            message = str(e)
            errors[name] = message[:1].upper() + message[1:]
    if errors:
        return None, errors
    return Expense(**values), {}
