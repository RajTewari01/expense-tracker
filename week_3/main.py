"""Command-line entry point: argparse subcommands that call into handlers.py.

Run with no command to get the interactive menu.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from contextlib import closing
from typing import Final, List, Optional

import handlers
import db
import menu
import storage
from handlers import UserError
from models import parse_month
from tracker import ExpenseTracker

EXAMPLES: Final[str] = """\
examples:
  python main.py import data/expenses.csv
  python main.py summary --month 2025-03
  python main.py add --category Food --description Lunch --amount 8.50
  python main.py search coffee
  python main.py budget set Food 90
  python main.py delete 7
  python main.py export --format csv --output backup.csv
  python main.py                          interactive menu
"""


def month_arg(text: str) -> str:
    try:
        return parse_month(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def id_arg(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"id must be a whole number, got {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"id must be 1 or higher, got {value}")
    return value


def common_options() -> argparse.ArgumentParser:
    """--db and --debug, accepted before or after the command.

    A fresh parser is built each time: parents share their option objects, and the
    shared defaults would otherwise be overwritten.
    """
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--db", metavar="PATH", default=argparse.SUPPRESS,
        help=f"database file (default: {db.DB_PATH.name} next to main.py)",
    )
    parent.add_argument(
        "--debug", action="store_true", default=argparse.SUPPRESS,
        help="show the full traceback on errors",
    )
    return parent


def month_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-m", "--month", type=month_arg, metavar="YYYY-MM",
                        help="only this month, e.g. 2025-03")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Expense tracker backed by SQLite.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common_options()],
    )
    parser.set_defaults(db=str(db.DB_PATH), debug=False, func=menu.run)
    sub = parser.add_subparsers(title="commands", dest="command", metavar="<command>")

    def add(name: str, help: str) -> argparse.ArgumentParser:
        return sub.add_parser(name, help=help, description=help, parents=[common_options()])

    p = add("import", "load a CSV file into the database (duplicates are skipped)")
    p.add_argument("path", help="CSV file with columns date,category,description,amount")
    p.set_defaults(func=handlers.handle_import)

    p = add("add", "add an expense (prompts for anything you leave out)")
    p.add_argument("--date", help="YYYY-MM-DD (prompt default: today)")
    p.add_argument("--category")
    p.add_argument("--description")
    p.add_argument("--amount")
    p.set_defaults(func=handlers.handle_add)

    p = add("list", "list expenses with their ids")
    month_option(p)
    p.set_defaults(func=handlers.handle_list)

    p = add("summary", "totals by category (or by month)")
    month_option(p)
    p.add_argument("--by", choices=["category", "month"], default="category",
                   help="what to group by (default: category)")
    p.set_defaults(func=handlers.handle_summary)

    p = add("biggest", "show the single largest expense")
    month_option(p)
    p.set_defaults(func=handlers.handle_biggest)

    p = add("search", "find expenses by description, ignoring case")
    p.add_argument("keyword", nargs="+", help="word or words to look for")
    p.set_defaults(func=handlers.handle_search)

    p = add("report", "write category totals to a JSON file")
    month_option(p)
    p.add_argument("-o", "--output", metavar="PATH",
                   help=f"where to write (default: {storage.REPORT_JSON_PATH.name})")
    p.set_defaults(func=handlers.handle_report)

    p = add("budget", "set monthly budgets and check them")
    budget_sub = p.add_subparsers(title="budget commands", dest="budget_command",
                                  metavar="<set|check>", required=True)
    b = budget_sub.add_parser("set", help="set a monthly budget for a category",
                              parents=[common_options()])
    b.add_argument("category", nargs="?", help="prompts if left out")
    b.add_argument("amount", nargs="?", help="prompts if left out")
    b.set_defaults(func=handlers.handle_budget_set)
    b = budget_sub.add_parser("check", help="show spending against budgets, per month",
                              parents=[common_options()])
    b.set_defaults(func=handlers.handle_budget_check)

    p = add("delete", "delete an expense by id (see `list`)")
    p.add_argument("id", type=id_arg)
    p.add_argument("-y", "--yes", action="store_true", help="don't ask for confirmation")
    p.set_defaults(func=handlers.handle_delete)

    p = add("export", "write every expense out to a file")
    p.add_argument("--format", choices=["csv"], default="csv")
    p.add_argument("-o", "--output", metavar="PATH", default="expenses_export.csv",
                   help="where to write (default: expenses_export.csv)")
    p.add_argument("--force", action="store_true", help="overwrite the file if it exists")
    p.set_defaults(func=handlers.handle_export)

    p = add("menu", "interactive menu (same as running with no command)")
    p.set_defaults(func=menu.run)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        with closing(db.connect(args.db)) as conn:
            args.func(ExpenseTracker(conn), args)
    except BrokenPipeError:
        # the reader (e.g. `| head`) closed early; not an error worth printing
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        return 130
    except (UserError, ValueError, OSError, sqlite3.Error) as e:
        if args.debug:
            raise
        print(f"Error: {handlers.describe_error(e, args.db)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
