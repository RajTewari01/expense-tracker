# Expense Tracker

A small command-line program that reads a CSV of expenses and prints totals by category and month, plus the single biggest expense. Standard library only, no dependencies.

Built as the foundation project for a Python learning track: file handling, functions, dictionaries and a menu loop, with nothing hidden behind a library.

## Features

- Loads expenses from a CSV using `csv.DictReader`
- Converts `amount` to `float` at load time, so every calculation works on numbers
- Skips malformed rows with a message on `stderr` instead of crashing
- Totals by category and by month (`YYYY-MM`), both built on one generic grouping function
- Finds the largest single expense
- Aligned, readable terminal output using f-string formatting
- Resolves the CSV path from the script's location, so it runs from any directory

## Requirements

- Python 3.8 or newer

## Quick start

```bash
git clone https://github.com/RajTewari01/expense-tracker.git
cd expense-tracker
python main.py
```

## Usage

The program shows a menu and waits for a choice:

```
1) Show all
2) Totals by category
3) Biggest expense
4) Totals by month
5) Quit
```

### 1) Show all

```
Date         Category       Description            Amount
---------------------------------------------------------
2025-03-01   Food           Groceries               45.20
2025-03-02   Transport      Bus pass                30.00
2025-03-04   Entertainment  Movie tickets           24.50
...
---------------------------------------------------------
TOTAL                                              625.88
```

(Truncated here; the program prints every row.)

### 2) Totals by category

```
Totals by category
------------------------
Bills            107.40
Entertainment     99.50
Food             174.29
Health            43.90
Shopping         109.49
Transport         91.30
------------------------
TOTAL            625.88
```

### 3) Biggest expense

```
Biggest expense: New headphones (Shopping) on 2025-03-18 - 89.99
```

### 4) Totals by month

```
Totals by month
------------------------
2025-03          356.03
2025-04          269.85
------------------------
TOTAL            625.88
```

Any other input prints an error and shows the menu again. Option 5 exits cleanly, and so do Ctrl+C and Ctrl+D.

## Data format

Expenses live in `data/expenses.csv` with a header row and four columns:

| Column        | Example         | Notes                                   |
| ------------- | --------------- | --------------------------------------- |
| `date`        | `2025-03-01`    | ISO format; the first 7 characters are used for monthly grouping |
| `category`    | `Food`          | Free text; each distinct value becomes its own group |
| `description` | `Groceries`     | Free text                               |
| `amount`      | `45.20`         | Must parse as a number                  |

```csv
date,category,description,amount
2025-03-01,Food,Groceries,45.20
2025-03-02,Transport,Bus pass,30.00
```

To use your own data, edit `data/expenses.csv` or change the path constant at the top of `main.py`.

## Project structure

```
expense-tracker/
├── main.py              # loading, calculations, printing, menu loop
├── data/
│   └── expenses.csv     # sample data (18 rows, March-April 2025)
└── README.md
```

## How it works

**Loading.** `load_expenses` reads each row into a dictionary and converts `amount` to `float`. A row whose amount is missing or can't be parsed is reported to `stderr` and skipped, so one bad line doesn't stop the program.

**Grouping.** Category and month totals share a single function, `group_totals(expenses, key_func)`. The `key_func` argument is a callable that takes one expense and returns the key to group it under:

```python
group_totals(expenses, lambda e: e["category"])   # by category
group_totals(expenses, lambda e: e["date"][:7])   # by month
```

Inside, each amount is added with `total[key] = total.get(key, 0) + amount`, which avoids a `KeyError` on the first occurrence of a key. Adding a new grouping (by weekday, by year) means writing one new lambda, not a new loop.

**Printing.** Output uses fixed-width f-string fields (`{name:<14} {amount:>8.2f}`) so columns stay aligned.

**Paths.** The CSV location is built from `Path(__file__).resolve().parent`, not the current working directory.

## Verifying the numbers

The category totals and the monthly totals each add up to the overall total (625.88 for the sample data). The overall figure in "Show all" is computed separately from the grouped totals, so the match is a real check.

## Limitations

- Reads the whole file into memory, which is fine for personal-scale data
- No add, edit or delete: the CSV is edited by hand
- Single currency, no currency symbols in the data
- No automated tests yet

## Roadmap

- Add expenses from the menu and append them to the CSV
- Filter by date range or category
- Unit tests for the calculation functions with `pytest`
- Export a summary report

## Author

Biswadeep Tewari ([@RajTewari01](https://github.com/RajTewari01))