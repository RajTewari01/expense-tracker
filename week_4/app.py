"""Flask dashboard on top of the same SQLite database the CLI uses.

Run it with:  flask --app app run
All database access goes through ExpenseTracker / db.py; there is no SQL in this file.
"""
from __future__ import annotations

import hmac
import io
import os
import secrets
from datetime import date
from typing import Any, Dict, Final, Optional, Tuple, TypeAlias, Union

from flask import (
    Blueprint,
    Flask,
    Response,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.wrappers import Response as WerkzeugResponse

import db
import storage
from models import FormErrors, PathLike, parse_month, validate_expense
from tracker import ExpenseTracker

ViewResult: TypeAlias = Union[str, Tuple[str, int], WerkzeugResponse]
FormValues: TypeAlias = Dict[str, str]

FORM_FIELDS: Final[Tuple[str, ...]] = ("date", "category", "description", "amount")
CSRF_ERROR: Final[str] = "The form expired or was not valid. Reload the page and try again."

bp = Blueprint("web", __name__)


# ---------- per-request helpers ----------


def get_tracker() -> ExpenseTracker:
    """One database connection per request, closed when the request ends."""
    if "tracker" not in g:
        g.conn = db.connect(current_app.config["DB_PATH"])
        g.tracker = ExpenseTracker(g.conn)
    return g.tracker


def close_connection(_error: Optional[BaseException] = None) -> None:
    g.pop("tracker", None)
    conn = g.pop("conn", None)
    if conn is not None:
        conn.close()


def csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = session["csrf_token"] = secrets.token_hex(16)
    return str(token)


def csrf_is_valid() -> bool:
    expected = session.get("csrf_token", "")
    sent = request.form.get("csrf_token", "")
    return bool(expected) and hmac.compare_digest(str(expected), sent)


def month_from_query() -> Tuple[Optional[str], Optional[str]]:
    """Read ?month=YYYY-MM. Returns (month, error); an empty value means all months."""
    raw = request.args.get("month", "").strip()
    if not raw:
        return None, None
    try:
        return parse_month(raw), None
    except ValueError as e:
        return None, str(e)


@bp.app_template_filter("money")
def money(value: float) -> str:
    return f"{value:,.2f}"


@bp.app_context_processor
def template_globals() -> Dict[str, Any]:
    return {"csrf_token": csrf_token}


# ---------- pages ----------


@bp.get("/")
def index() -> ViewResult:
    tracker = get_tracker()
    category_totals = tracker.totals_by_category()
    return render_template(
        "index.html",
        total=tracker.total_spent(),  # its own query, independent of the rows below
        count=tracker.count(),
        category_totals=category_totals,
        month_totals=tracker.totals_by_month(),
        biggest=tracker.biggest_expense(),
        chart={
            "labels": list(category_totals),
            "values": [round(amount, 2) for amount in category_totals.values()],
        },
    )


@bp.get("/expenses")
def expenses() -> ViewResult:
    tracker = get_tracker()
    month, error = month_from_query()
    html = render_template(
        "expenses.html",
        expenses=tracker.expenses(month, newest_first=True),
        total=tracker.total_spent(month),
        month=month,
        months=list(tracker.totals_by_month()),
        error=error,
    )
    return (html, 400) if error else html


def render_add_form(
    tracker: ExpenseTracker, values: FormValues, errors: FormErrors, status: int = 200
) -> ViewResult:
    html = render_template(
        "add.html",
        values=values,
        errors=errors,
        categories=list(tracker.totals_by_category()),
    )
    return html, status


@bp.route("/add", methods=["GET", "POST"])
def add() -> ViewResult:
    tracker = get_tracker()
    if request.method == "GET":
        return render_add_form(tracker, {"date": date.today().isoformat()}, {})

    values = {name: request.form.get(name, "").strip() for name in FORM_FIELDS}
    if not csrf_is_valid():
        return render_add_form(tracker, values, {"form": CSRF_ERROR}, 400)

    expense, errors = validate_expense(values)
    if expense is None:
        return render_add_form(tracker, values, errors, 400)

    tracker.add(expense)
    flash(f"Added: {expense.description} ({expense.amount:,.2f}) in {expense.category}", "success")

    over = tracker.budget_overrun(expense.category, expense.month)
    if over:
        budget = tracker.get_budgets()[expense.category]
        flash(
            f"{expense.category} is over its {budget:,.2f} budget for {expense.month} "
            f"by {over:,.2f}",
            "warning",
        )
    return redirect(url_for("web.expenses", month=expense.month))


@bp.get("/export.csv")
def export_csv() -> ViewResult:
    """Download the expenses (one month, or all) in the same format `import` reads."""
    month, error = month_from_query()
    if error:
        return error, 400

    buffer = io.StringIO()
    storage.write_rows(buffer, get_tracker().expenses(month))
    filename = f"expenses-{month}.csv" if month else "expenses.csv"
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------- app factory ----------


def create_app(
    db_path: Optional[PathLike] = None, config: Optional[Dict[str, Any]] = None
) -> Flask:
    """`flask --app app run` calls this with no arguments.

    The database defaults to $EXPENSES_DB, then expenses.db next to main.py, so the
    web app and the CLI see the same data.
    """
    app = Flask(__name__)
    app.config.update(
        DB_PATH=str(db_path or os.environ.get("EXPENSES_DB") or db.DB_PATH),
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    )
    app.config.update(config or {})
    app.teardown_appcontext(close_connection)
    app.register_blueprint(bp)
    return app


if __name__ == "__main__":
    create_app().run()
