# Expense Tracker

A command-line expense tracker in pure Python, backed by SQLite. Import a CSV, add expenses, search, summarise by category or month, set monthly budgets, and export the data back out. Standard library only.

Built week by week as part of a Python learning track:

| Week | What it added |
| ---- | ------------- |
| 1 | Read a CSV and print totals |
| 2 | Classes, modules, data cleaning, add/search, JSON report, budgets |
| 3 | SQLite storage, `argparse` subcommands, error handling (this version) |

## Requirements

Python 3.10 or newer (the code uses `typing.TypeAlias`). No packages to install.

## Quick start

```bash
git clone https://github.com/RajTewari01/expense-tracker.git
cd expense-tracker
python main.py import data/expenses.csv
python main.py summary
```

The database file, `expenses.db`, is created next to `main.py` on first run and is not committed to git. Run `python main.py` with no command for the interactive menu.

## Commands

| Command | What it does |
| ------- | ------------ |
| `import PATH` | Load a CSV into the database. Cleans rows, skips invalid ones, never adds the same data twice |
| `add` | Add an expense. Pass `--date --category --description --amount`, or leave any out to be prompted |
| `list [-m YYYY-MM]` | List expenses with their ids |
| `summary [-m YYYY-MM] [--by category\|month]` | Totals, grouped in SQL, with an independent grand total |
| `biggest [-m YYYY-MM]` | The single largest expense |
| `search KEYWORD...` | Find expenses by description, ignoring case |
| `report [-m YYYY-MM] [-o PATH]` | Write category totals to `report.json` |
| `budget set CATEGORY AMOUNT` | Set a monthly budget for a category |
| `budget check` | Spending against budgets, per month |
| `delete ID [-y]` | Delete an expense (asks first unless `-y`) |
| `export --format csv [-o PATH] [--force]` | Write every expense to a CSV that `import` can read back |
| `menu` | Interactive menu (also what you get with no command) |

`--db PATH` points at a different database file and `--debug` shows the full traceback on errors. Both work before or after the command. `python main.py --help` lists everything.

## Examples

### Import

```
$ python main.py import data/expenses.csv
Skipped line 21: amount is empty
Skipped line 22: amount must be a number, got 'abc'
Skipped line 23: date is empty
Imported 19 new expense(s) from expenses.csv. Skipped 0 duplicate(s) and 3 invalid row(s).
```

Running it again is safe:

```
$ python main.py import data/expenses.csv
Imported 0 new expense(s) from expenses.csv. Skipped 19 duplicate(s) and 3 invalid row(s).
Nothing new to import: this data is already in the database.
```

The reason for each skipped row goes to `stderr` with its line number, so `import ... 2>/dev/null` keeps just the summary.

### Summary

```
$ python main.py summary
Totals by category
-----------------------
Bills            107.40
Entertainment     99.50
Food             181.79
Health            43.90
Shopping         109.49
Transport         91.30
-----------------------
TOTAL            633.38
```

```
$ python main.py summary --month 2025-03
Totals by category (2025-03)
-----------------------
Bills             97.40
Entertainment     24.50
Food              76.94
Health            15.90
Shopping          89.99
Transport         51.30
-----------------------
TOTAL            356.03
```

The footer comes from its own `SUM` query, not from adding up the rows above it, so the two figures check each other.

### Add, search and budgets

```
$ python main.py add --date 2025-04-30 --category food --description Lunch --amount 5
Added #20: 2025-04-30   Food           Lunch                    5.00
Warning: Food is over its 90.00 budget for 2025-04 by 19.85
```

```
$ python main.py search HEADPHONES
1 match(es) for 'HEADPHONES'
  ID  Date         Category       Description            Amount
---------------------------------------------------------------
   9  2025-03-18   Shopping       New headphones          89.99
---------------------------------------------------------------
TOTAL                                                     89.99
```

```
$ python main.py budget check
Budget check (per month)
Month    Category          Spent   Budget  Status
----------------------------------------------------
2025-03  Food              76.94    90.00  ok
2025-04  Food             104.85    90.00  !! OVER by 14.85
```

### Errors are one line, not a traceback

```
$ python main.py import data/nope.csv
Error: file not found: data/nope.csv
$ python main.py add --category Food --description Lunch --amount abc
Error: amount must be a number, got 'abc'
$ python main.py delete 999
Error: no expense with id 999
$ python main.py import data
Error: data is a folder, not a CSV file
```

Bad input gets `Error: ...` on `stderr` and exit code 1. Wrong usage (an unknown command, a bad `--month`) gets argparse's usage message and exit code 2.

## Data cleaning

The same rules apply to CSV rows and to anything typed into `add`.

| Field         | Rule |
| ------------- | ---- |
| `date`        | A real date as `YYYY-MM-DD`, 1900 to 2100. `2025-4-1` becomes `2025-04-01`, `2025-02-30` is rejected |
| `category`    | Spaces trimmed, capitalised: `food`, `FOOD` and ` Food ` are one category |
| `description` | Spaces trimmed and collapsed, must not be empty |
| `amount`      | A number above zero, rounded to the cent. Blank, text, `nan`, `inf`, zero and negative values are rejected |

Header names are matched ignoring case and spaces, and a UTF-8 BOM from Excel is handled. A missing column, a folder, or a binary file stops the import with a clear message.

## Duplicates

Importing a file you already imported adds nothing and says so. Duplicates are counted, not blocked outright: if a file contains the same expense twice (two identical coffees on one day), both are imported the first time, and neither the second time. Adding an expense by hand never counts as a duplicate, so buying the same coffee twice works.

## Database

```sql
CREATE TABLE expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    category    TEXT NOT NULL CHECK (length(category) > 0),
    description TEXT NOT NULL CHECK (length(description) > 0),
    amount      REAL NOT NULL CHECK (amount > 0)
);
CREATE TABLE budgets (
    category TEXT PRIMARY KEY,
    amount   REAL NOT NULL CHECK (amount > 0)
);
```

Every statement in `db.py` uses `?` placeholders and the SQL text is never built with f-strings. Month filters use `WHERE date LIKE ?` with the pattern passed as a parameter. Searching registers a Unicode-aware `casefold` function in SQLite, because the built-in `lower()` and `LIKE` only ignore case for ASCII.

## Project structure

```
expense-tracker/
├── main.py        # argparse parser and entry point, turns errors into one line
├── handlers.py    # one function per command, plus prompting
├── menu.py        # interactive menu, calls the same handlers
├── tracker.py     # ExpenseTracker: application logic on top of the database
├── db.py          # connection, schema, every SQL statement, CSV import
├── storage.py     # CSV and report.json reading and writing
├── models.py      # Expense, BudgetLine, validation helpers, shared type aliases
├── display.py     # turns results into text for the terminal
├── data/
│   └── expenses.csv   # sample data, including deliberately messy rows
└── report.json        # sample output of `report`
```

Dependencies only point one way: `models` is imported by everything and imports nothing from the project; `storage` and `db` know about files and SQL; `tracker` knows about neither the terminal nor argparse.

## Limitations

- Amounts are stored as floats rounded to the cent, not integer cents or `Decimal`
- No edit command: delete and add again
- Budgets are monthly per category and apply to every month
- Single currency
- No automated tests yet

## Roadmap

- Week 4: web dashboard, tests and a demo

## Author

Biswadeep Tewari ([@RajTewari01](https://github.com/RajTewari01))
