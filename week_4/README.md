# Expense Tracker

An expense tracker in pure Python with two ways to use it: a command-line tool and a small Flask web dashboard. Both work on the same SQLite database, so an expense added in the browser shows up in the terminal and the other way round.

Built week by week as part of a Python learning track:

| Week | What it added |
| ---- | ------------- |
| 1 | Read a CSV and print totals |
| 2 | Classes, modules, data cleaning, add/search, JSON report, budgets |
| 3 | SQLite storage, `argparse` subcommands, error handling |
| 4 | Flask dashboard, pytest tests, this README |

## Features

- **Web dashboard:** totals, a category table, a bar chart, a month filter, an add-expense form and a CSV download
- **Command line:** import, add, list, summary, search, report, budgets, delete and export
- **Data cleaning:** blank rows, bad numbers, impossible dates and stray spaces are fixed or skipped, with a reason for each
- **Safe by default:** every SQL statement uses `?` placeholders, forms carry a CSRF token, and page output is escaped
- **Tested:** a pytest suite runs against a throwaway database for each test
- Standard library plus Flask. Nothing else to install for the app itself.

## Setup

You need Python 3.10 or newer.

```bash
git clone https://github.com/RajTewari01/expense-tracker.git
cd expense-tracker

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

## Quick start

```bash
python main.py import data/expenses.csv    # load the sample data
flask --app app run                        # start the dashboard
```

Open <http://127.0.0.1:5000>. On macOS port 5000 can be taken by AirPlay Receiver; use `flask --app app run -p 5001` instead.

The database file, `expenses.db`, is created next to `main.py` and is not committed to git.

## Web dashboard

| Page | What it does |
| ---- | ------------ |
| `/` | Total spent, expense count, biggest expense, category table, bar chart, totals by month |
| `/expenses` | Every expense, newest first. Filter with `?month=2025-03` or the dropdown |
| `/add` | Form for a new expense. A bad amount shows an error and saves nothing |
| `/export.csv` | Download as CSV, for one month with `?month=2025-03` or everything |

Settings are environment variables, both optional:

| Variable | Default |
| -------- | ------- |
| `EXPENSES_DB` | `expenses.db` next to `main.py`, the same file the CLI uses |
| `SECRET_KEY` | A random key on each start. Set it if you want form sessions to survive a restart |

`flask --app app run --debug` reloads the app when you edit code. The bar chart loads Chart.js from a CDN, so it needs an internet connection; everything else works offline.

## Command line

```
python main.py --help
```

| Command | What it does |
| ------- | ------------ |
| `import PATH` | Load a CSV. Cleans rows, skips invalid ones, never adds the same data twice |
| `add` | Add an expense with `--date --category --description --amount`, or be prompted for what you leave out |
| `list [-m YYYY-MM]` | List expenses with their ids |
| `summary [-m YYYY-MM] [--by category\|month]` | Totals grouped in SQL, with an independent grand total |
| `biggest [-m YYYY-MM]` | The single largest expense |
| `search KEYWORD...` | Find expenses by description, ignoring case |
| `report [-m YYYY-MM] [-o PATH]` | Write category totals to `report.json` |
| `budget set CATEGORY AMOUNT` | Set a monthly budget for a category |
| `budget check` | Spending against budgets, per month |
| `delete ID [-y]` | Delete an expense (asks first unless `-y`) |
| `export --format csv [-o PATH] [--force]` | Write every expense to a CSV that `import` can read back |
| `menu` | Interactive menu, also what you get with no command |

`--db PATH` uses a different database file and `--debug` shows the full traceback on errors. Both work before or after the command.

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

```
$ python main.py budget check
Budget check (per month)
Month    Category          Spent   Budget  Status
----------------------------------------------------
2025-03  Food              76.94    90.00  ok
2025-04  Food             104.85    90.00  !! OVER by 14.85
```

Mistakes give one readable line on `stderr` and exit code 1, never a traceback:

```
$ python main.py import data/nope.csv
Error: file not found: data/nope.csv
$ python main.py add --category Food --description Lunch --amount abc
Error: amount must be a number, got 'abc'
$ python main.py delete 999
Error: no expense with id 999
```

## Tests

```bash
pytest
```

The tests cover the cleaning rules, category totals against the grand total, the month filter, adding and persisting an expense, importing twice, search, budgets, and the web pages: the dashboard, the month filter, a valid form submit, an invalid amount, a missing CSRF token, HTML escaping and the CSV download. Each test gets its own database in pytest's `tmp_path`, so nothing touches `expenses.db`.

## Screenshots

![Dashboard](docs/dashboard.png)

![Expenses page filtered to one month](docs/expenses.png)

![Add expense form showing an invalid amount](docs/add-expense.png)

## Data cleaning

The same rules apply to CSV rows, the `add` command and the web form.

| Field         | Rule |
| ------------- | ---- |
| `date`        | A real date as `YYYY-MM-DD`, 1900 to 2100. `2025-4-1` becomes `2025-04-01`, `2025-02-30` is rejected |
| `category`    | Spaces trimmed, capitalised: `food`, `FOOD` and ` Food ` are one category |
| `description` | Spaces trimmed and collapsed, must not be empty |
| `amount`      | A number above zero, rounded to the cent. Blank, text, `nan`, `inf`, zero and negative values are rejected |

Header names are matched ignoring case and spaces, and a UTF-8 BOM from Excel is handled. A missing column, a folder or a binary file stops the import with a clear message. The web form reports every invalid field at once.

## Duplicates

Importing a file you already imported adds nothing and says so. Duplicates are counted, not blocked outright: if a file contains the same expense twice (two identical coffees on one day), both are imported the first time and neither the second time. Adding an expense by hand never counts as a duplicate, so buying the same coffee twice works.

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

Month filters use `WHERE date LIKE ?` with the pattern passed as a parameter. Search registers a Unicode-aware `casefold` function in SQLite, because the built-in `lower()` and `LIKE` only ignore case for ASCII.

## Project structure

```
expense-tracker/
├── app.py           # Flask app factory and routes (no SQL in here)
├── templates/       # base, index, expenses and add pages (Jinja)
├── static/style.css
├── main.py          # CLI: argparse parser and entry point
├── handlers.py      # one function per CLI command, plus prompting
├── menu.py          # interactive menu
├── tracker.py       # ExpenseTracker: application logic on top of the database
├── db.py            # connection, schema, every SQL statement, CSV import
├── storage.py       # CSV and report.json reading and writing
├── models.py        # Expense, BudgetLine, validation helpers, shared type aliases
├── display.py       # formats results for the terminal
├── tests/           # pytest suite and fixtures
├── data/expenses.csv    # sample data, including deliberately messy rows
├── report.json          # sample output of `report`
├── requirements.txt
└── pytest.ini
```

Dependencies point one way: `models` imports nothing from the project; `storage` and `db` handle files and SQL; `tracker` knows neither the terminal nor Flask; `app.py` and `main.py` are two front ends over the same `ExpenseTracker`.

## How it works

- **One database layer.** Both front ends call `ExpenseTracker`, which calls `db.py`. The Flask routes contain no SQL, and one request opens one connection that is closed when the request ends.
- **One validation path.** `parse_date`, `parse_amount` and friends are used by CSV import, the CLI and the web form, so the three can't disagree about what a valid expense is.
- **Post, redirect, get.** A valid form post saves the expense and redirects to that month's list, where a message confirms it. A refresh doesn't submit it twice.
- **CSRF token.** The form carries a random token stored in the session; a post without a matching token is rejected.
- **Escaping.** Jinja escapes everything it prints, so a description like `<script>` is shown as text. The chart data is passed through `tojson`.

## Limitations

- No login. This is a single-user local tool: run it on your own machine, not on a public server
- The web app can add and list but not edit or delete; use `python main.py delete ID` for that
- Amounts are floats rounded to the cent, not integer cents or `Decimal`
- Single currency, and budgets apply to every month
- The CSV download does not neutralise spreadsheet formulas, so open files from untrusted data with care

## Author

Biswadeep Tewari ([@RajTewari01](https://github.com/RajTewari01))
