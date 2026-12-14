# Expense Tracker

A command-line expense tracker in pure Python. It reads a CSV of expenses, cleans messy rows, prints totals, lets you add and search expenses, exports a JSON report and warns when a category goes over its monthly budget. Standard library only.

Built week by week as part of a Python learning track. Week 1 was a single script that summarised a CSV. Week 2 (this version) splits it into classes and modules and handles real-world data.

## Features

- Totals by category and by month, plus the biggest single expense
- Data cleaning on load: blank rows, bad numbers, invalid dates and stray spaces are fixed or skipped, and the number of skipped rows is reported
- Add an expense from the menu with validated input; it is appended to the CSV and survives a restart
- Case-insensitive search on descriptions
- Export category totals to `report.json`
- Monthly budget per category with an over-budget warning (stretch goal)
- Runs from any directory: paths are resolved from the script's location

## Requirements

Python 3.8 or newer. No packages to install.

## Quick start

```bash
git clone https://github.com/RajTewari01/expense-tracker.git
cd expense-tracker
python main.py
```

## Menu

```
1) Show all
2) Totals by category
3) Biggest expense
4) Totals by month
5) Add expense
6) Search
7) Export report
8) Set budget
9) Budget check
0) Quit
```

Ctrl+C or Ctrl+D inside a prompt cancels that action. At the menu they exit the program.

On start-up the program tells you what it loaded:

```
Loaded 19 expenses, skipped 3 invalid row(s).
```

The reason for each skipped row goes to `stderr`, with the line number:

```
Error :: amount is empty :: Skipping line 21
Error :: amount must be a number, got 'abc' :: Skipping line 22
Error :: date is empty :: Skipping line 23
```

### Totals by category

```
Totals by category
------------------------
Bills            107.40
Entertainment     99.50
Food             181.79
Health            43.90
Shopping         109.49
Transport         91.30
------------------------
TOTAL            633.38
```

The footer comes from `total_spent()`, not from adding up the rows above it, so the two figures are an independent check on each other.

### Search

```
Keyword: HEADPHONES

1 match(es) for 'HEADPHONES'
Date         Category       Description            Amount
---------------------------------------------------------
2025-03-18   Shopping       New headphones          89.99
---------------------------------------------------------
TOTAL                                              89.99
```

### Add expense

Each field is validated and asked again if it's wrong. Pressing Enter on the date uses today's date.

```
Date (YYYY-MM-DD) [today]: 2025-04-30
Category: food
Description: Lunch
Amount: abc
  amount must be a number, got 'abc', try again.
Amount: 5
Added: 2025-04-30   Food           Lunch                    5.00
```

### Budgets

```
Category: food
Monthly budget: 90

Budget check (per month)
Month    Category          Spent   Budget  Status
----------------------------------------------------
2025-03  Food              76.94    90.00  ok
2025-04  Food             104.85    90.00  !! OVER by 14.85
```

Budgets are saved to `data/budgets.json`. Adding an expense that pushes a category over its budget prints a warning straight away.

### Export report

Option 7 writes `report.json` in the project folder:

```json
{
  "total_spent": 633.38,
  "expense_count": 19,
  "category_totals": {
    "Bills": 107.4,
    "Entertainment": 99.5,
    "Food": 181.79,
    "Health": 43.9,
    "Shopping": 109.49,
    "Transport": 91.3
  }
}
```

## Data format

`data/expenses.csv` has a header row and four columns:

```csv
date,category,description,amount
2025-03-01,Food,Groceries,45.20
```

The sample file also contains deliberately messy rows at the end to show the cleaning in action:

```csv
2025-04-24,  food  ,  Street snacks  ,  7.50
2025-04-25,Transport,Metro card,
2025-04-26,Bills,Water bill,abc
,,,
```

The first one is fixed and loaded. The other three are skipped.

### Cleaning rules

| Field         | Rule                                                                                  |
| ------------- | ------------------------------------------------------------------------------------- |
| `date`        | Must be a real date as `YYYY-MM-DD` (`2025-4-1` becomes `2025-04-01`, `2025-02-30` is skipped) |
| `category`    | Spaces trimmed, capitalised, so `food`, `FOOD` and ` Food ` are one category          |
| `description` | Spaces trimmed and collapsed, must not be empty                                       |
| `amount`      | Must be a number above zero, rounded to the cent. Blank, text, `nan`, `inf`, zero and negative values are skipped |

Header names are matched ignoring case and surrounding spaces, and a UTF-8 BOM from Excel is handled. A missing column stops the load with a clear message. A missing or empty CSV just starts with no expenses and is created on the first add.

## Project structure

```
expense-tracker/
├── main.py        # menu only
├── tracker.py     # Expense, ExpenseTracker, BudgetLine and the validation helpers
├── storage.py     # CSV, report.json and budgets.json reading and writing
├── display.py     # turns results into text for the terminal
├── data/
│   └── expenses.csv
├── report.json    # generated by menu option 7
└── README.md
```

## How it works

**One validation path.** `parse_date`, `parse_amount`, `parse_category` and `parse_description` each take raw text and return a clean value or raise `ValueError` with a readable reason. `Expense.from_raw` uses them for CSV rows and the "Add expense" prompt uses them directly, so loading and typing in new data follow the same rules.

**Logic in classes.** `ExpenseTracker` holds the expenses and budgets and does every calculation. Category and month totals share one private method, `_group_totals(key_func)`, where `key_func` is a callable that returns the group for each expense:

```python
self._group_totals(lambda e: e.category)   # by category
self._group_totals(lambda e: e.month)      # by month
```

**Storage is separate.** Nothing in `tracker.py` touches a file. `storage.py` handles all reading and writing, so swapping the CSV for a database later only changes that module.

**Safe appends.** Adding an expense first checks whether the file ends with a newline and writes the header if the file is new, so a hand-edited CSV can't end up with two rows glued on one line. The row is written to disk before it is added to memory, so a failed write doesn't leave the program showing data that isn't saved.

**Paths.** All paths come from `Path(__file__).resolve().parent`, so it doesn't matter which directory you run it from.

## Limitations

- Single currency, and amounts are stored to the cent as floats
- No edit or delete: change the CSV by hand
- Budgets are monthly per category and apply to every month
- No automated tests yet

## Roadmap

- Week 3: SQLite storage and stronger error handling
- Week 4: web dashboard, tests and a demo

## Author

Biswadeep Tewari ([@RajTewari01](https://github.com/RajTewari01))
