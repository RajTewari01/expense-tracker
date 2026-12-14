"""Shared fixtures. Every test gets its own throwaway database in pytest's tmp_path."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Callable, Final, Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

import db
from app import create_app
from tracker import ExpenseTracker

# Five valid rows (one needs cleaning) and three bad ones: empty amount, text amount, blank row.
SAMPLE_CSV: Final[str] = """date,category,description,amount
2025-03-01,Food,Groceries,45.20
2025-03-02,Transport,Bus pass,30.00
2025-03-18,Shopping,New headphones,89.99
2025-04-01,Food,Groceries,52.10
2025-04-24,  food  ,  Street snacks  ,  7.50
2025-04-25,Transport,Metro card,
2025-04-26,Bills,Water bill,abc
,,,
"""


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connection = db.connect(tmp_path / "test.db")
    yield connection
    connection.close()


@pytest.fixture
def tracker(conn: sqlite3.Connection) -> ExpenseTracker:
    return ExpenseTracker(conn)


@pytest.fixture
def sample_csv(tmp_path: Path) -> Path:
    path = tmp_path / "sample.csv"
    path.write_text(SAMPLE_CSV, encoding="utf-8")
    return path


@pytest.fixture
def loaded(tracker: ExpenseTracker, sample_csv: Path) -> ExpenseTracker:
    """A tracker that already holds the five valid sample rows."""
    tracker.import_csv(sample_csv)
    return tracker


@pytest.fixture
def app(tmp_path: Path) -> Flask:
    return create_app(tmp_path / "web.db", {"TESTING": True, "SECRET_KEY": "test-key"})


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture
def web_tracker(app: Flask) -> Iterator[ExpenseTracker]:
    """A tracker on the same database file the web app uses, for seeding and checking."""
    connection = db.connect(app.config["DB_PATH"])
    yield ExpenseTracker(connection)
    connection.close()


@pytest.fixture
def post_expense(client: FlaskClient) -> Callable[..., TestResponse]:
    """Submit the add form with a valid CSRF token. Pass fields to override the defaults."""

    def submit(**fields: str) -> TestResponse:
        with client.session_transaction() as session:
            session["csrf_token"] = "test-token"
        data = {
            "csrf_token": "test-token",
            "date": "2025-04-30",
            "category": "Food",
            "description": "Lunch",
            "amount": "8.50",
        }
        data.update(fields)
        return client.post("/add", data=data)

    return submit
