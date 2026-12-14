"""Interactive menu (what `python main.py` shows with no command). It calls the same
handler functions as the subcommands, so both behave the same."""
from __future__ import annotations

import sqlite3
from argparse import Namespace
from typing import Callable, Dict, Final, TypeAlias

import handlers
from handlers import UserError
from tracker import ExpenseTracker

MENU: Final[str] = (
    "\n1) Show all"
    "\n2) Totals by category"
    "\n3) Biggest expense"
    "\n4) Totals by month"
    "\n5) Add expense"
    "\n6) Search"
    "\n7) Export report"
    "\n8) Set budget"
    "\n9) Budget check"
    "\n0) Quit"
)

Action: TypeAlias = Callable[[ExpenseTracker], None]


def _search(tracker: ExpenseTracker) -> None:
    handlers.handle_search(tracker, Namespace(keyword=[input("Keyword: ")]))


ACTIONS: Final[Dict[str, Action]] = {
    "1": lambda t: handlers.handle_list(t, Namespace(month=None)),
    "2": lambda t: handlers.handle_summary(t, Namespace(month=None, by="category")),
    "3": lambda t: handlers.handle_biggest(t, Namespace(month=None)),
    "4": lambda t: handlers.handle_summary(t, Namespace(month=None, by="month")),
    "5": lambda t: handlers.handle_add(
        t, Namespace(date=None, category=None, description=None, amount=None)
    ),
    "6": _search,
    "7": lambda t: handlers.handle_report(t, Namespace(month=None, output=None)),
    "8": lambda t: handlers.handle_budget_set(t, Namespace(category=None, amount=None)),
    "9": lambda t: handlers.handle_budget_check(t, Namespace()),
}


def run(tracker: ExpenseTracker, args: Namespace) -> None:
    print(f"{tracker.count()} expenses in the database.")

    while True:
        print(MENU)
        try:
            choice = input("Choose: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            return

        if choice == "0":
            print("Bye!")
            return

        action = ACTIONS.get(choice)
        if action is None:
            print("Invalid choice, enter 0-9.")
            continue

        try:
            action(tracker)
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
        except (UserError, ValueError, OSError, sqlite3.Error) as e:
            print(f"Error: {handlers.describe_error(e)}")
