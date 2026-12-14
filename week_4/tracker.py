"""ExpenseTracker: the application logic, reading and writing through the database."""
from __future__ import annotations

import sqlite3
from typing import Iterable, List, Optional

import db
from models import BudgetLine, Expense, PathLike, ReportType, Totals


class ExpenseTracker:
    """Everything the handlers need, on top of one open database connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # ---------- expenses ----------

    def add(self, expense: Expense) -> Expense:
        """Save the expense and set its id."""
        expense.id = db.add_expense(self.conn, expense)
        return expense

    def expenses(self, month: Optional[str] = None, newest_first: bool = False) -> List[Expense]:
        return db.get_all(self.conn, month, newest_first)

    def get(self, expense_id: int) -> Optional[Expense]:
        return db.get_expense(self.conn, expense_id)

    def delete(self, expense_id: int) -> bool:
        return db.delete_expense(self.conn, expense_id)

    def count(self, month: Optional[str] = None) -> int:
        return db.count_expenses(self.conn, month)

    def import_csv(self, path: PathLike) -> db.ImportResult:
        return db.import_csv(self.conn, path)

    def search(self, keyword: str) -> List[Expense]:
        """Expenses whose description contains keyword, ignoring case."""
        needle = keyword.strip()
        if not needle:
            return []
        return db.search_descriptions(self.conn, needle)

    # ---------- totals ----------

    @staticmethod
    def total_of(expenses: Iterable[Expense]) -> float:
        return sum(e.amount for e in expenses)

    def total_spent(self, month: Optional[str] = None) -> float:
        return db.total_spent(self.conn, month)

    def totals_by_category(self, month: Optional[str] = None) -> Totals:
        return db.totals_by_category(self.conn, month)

    def totals_by_month(self, month: Optional[str] = None) -> Totals:
        return db.totals_by_month(self.conn, month)

    def biggest_expense(self, month: Optional[str] = None) -> Optional[Expense]:
        return db.biggest_expense(self.conn, month)

    # ---------- budgets ----------

    def set_budget(self, category: str, amount: float) -> None:
        """Expects values that already went through parse_category / parse_amount."""
        db.set_budget(self.conn, category, amount)

    def get_budgets(self) -> Totals:
        return db.get_budgets(self.conn)

    def budget_overrun(self, category: str, month: str) -> float:
        """How far a category is over its budget in a month (0.0 if under or no budget)."""
        budget = self.get_budgets().get(category)
        if budget is None:
            return 0.0
        spent = db.category_month_spend(self.conn, category, month)
        return max(0.0, round(spent - budget, 2))

    def budget_report(self) -> List[BudgetLine]:
        return db.budget_lines(self.conn)

    # ---------- export ----------

    def category_report(self, month: Optional[str] = None) -> ReportType:
        report: ReportType = {
            "total_spent": round(self.total_spent(month), 2),
            "expense_count": self.count(month),
            "category_totals": {
                category: round(total, 2)
                for category, total in self.totals_by_category(month).items()
            },
        }
        return {"month": month, **report} if month else report
