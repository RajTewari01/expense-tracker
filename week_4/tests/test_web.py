"""The Flask pages, through Flask's test client and a throwaway database."""
from __future__ import annotations

from typing import Callable

from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from models import Expense
from tracker import ExpenseTracker


def seed(tracker: ExpenseTracker) -> None:
    for row in [
        ("2025-03-01", "Food", "Groceries", "45.20"),
        ("2025-03-18", "Shopping", "New headphones", "89.99"),
        ("2025-04-01", "Food", "April groceries", "52.10"),
    ]:
        tracker.add(Expense.from_raw(*row))


def test_dashboard_shows_empty_state(client: FlaskClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert b"No expenses yet" in response.data


def test_dashboard_shows_total_and_category_table(client: FlaskClient, web_tracker: ExpenseTracker) -> None:
    seed(web_tracker)
    page = client.get("/").get_data(as_text=True)

    assert "187.29" in page  # total spent
    assert "<td>Food</td>" in page and "97.30" in page
    assert "<td>Shopping</td>" in page and "89.99" in page
    assert 'id="chart-data"' in page


def test_expenses_page_month_filter(client: FlaskClient, web_tracker: ExpenseTracker) -> None:
    seed(web_tracker)
    page = client.get("/expenses?month=2025-03").get_data(as_text=True)

    assert "Groceries" in page and "New headphones" in page
    assert "April groceries" not in page
    assert "135.19" in page  # total for March only


def test_invalid_month_is_an_error_not_a_crash(client: FlaskClient, web_tracker: ExpenseTracker) -> None:
    seed(web_tracker)
    response = client.get("/expenses?month=banana")

    assert response.status_code == 400
    assert b"month must be YYYY-MM" in response.data


def test_valid_form_saves_and_shows_on_the_list(
    client: FlaskClient, post_expense: Callable[..., TestResponse]
) -> None:
    response = post_expense(description="Team lunch", amount="8.50")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/expenses?month=2025-04")

    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Team lunch" in page and "8.50" in page
    assert "Added: Team lunch" in page  # flash message


def test_invalid_amount_shows_an_error_and_saves_nothing(
    client: FlaskClient, post_expense: Callable[..., TestResponse], web_tracker: ExpenseTracker
) -> None:
    response = post_expense(amount="abc", description="Should not be saved")

    assert response.status_code == 400
    assert b"Amount must be a number" in response.data
    assert b"Should not be saved" in response.data  # the form keeps what was typed
    assert web_tracker.count() == 0


def test_form_without_a_valid_token_is_rejected(client: FlaskClient, web_tracker: ExpenseTracker) -> None:
    response = client.post(
        "/add",
        data={"csrf_token": "forged", "date": "2025-04-30", "category": "Food",
              "description": "Sneaky", "amount": "5"},
    )

    assert response.status_code == 400
    assert web_tracker.count() == 0


def test_user_text_is_escaped_in_pages(
    client: FlaskClient, post_expense: Callable[..., TestResponse]
) -> None:
    post_expense(description="<script>alert(1)</script>")
    page = client.get("/expenses").get_data(as_text=True)

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_csv_download_for_a_month(client: FlaskClient, web_tracker: ExpenseTracker) -> None:
    seed(web_tracker)
    response = client.get("/export.csv?month=2025-03")

    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert 'filename="expenses-2025-03.csv"' in response.headers["Content-Disposition"]
    lines = response.get_data(as_text=True).splitlines()
    assert lines[0] == "date,category,description,amount"
    assert len(lines) == 3  # header + the two March rows
