import sqlite3
from datetime import date

import pytest

from expenses import db

from .conftest import TODAY


def test_seed_covers_the_expected_expenses(settings):
    info = db.describe(settings.database_path, 1)
    assert {"Electronics", "Utilities", "Car Insurance", "Kids School"} <= set(info["categories"])
    assert info["last_date"] <= TODAY.isoformat()
    for item in ("laptop, 14", "mobile phone"):
        assert db.find_expenses(settings.database_path, 1, search=item)["matching_count"] == 1


def test_init_is_idempotent(settings):
    before = db.describe(settings.database_path, 1)["expense_count"]
    assert db.init_db(settings.database_path, "alex", "whatever-else") is False
    assert db.describe(settings.database_path, 1)["expense_count"] == before


def test_filters_combine(settings):
    result = db.find_expenses(
        settings.database_path,
        1,
        category="car insurance",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 3, 31),
    )
    assert [e["date"] for e in result["expenses"]] == ["2026-03-08", "2026-02-08", "2026-01-08"]
    assert result["matching_total"] == 235.50


def test_total_covers_all_matches_when_limited(settings):
    full = db.find_expenses(settings.database_path, 1, category="Groceries", limit=200)
    page = db.find_expenses(settings.database_path, 1, category="Groceries", limit=2)
    assert page["returned_count"] == 2
    assert page["matching_total"] == full["matching_total"]
    assert full["matching_total"] == pytest.approx(sum(e["amount"] for e in full["expenses"]))


@pytest.mark.parametrize("group_by", ["category", "month", "merchant", "payment_method"])
def test_every_grouping_adds_up_to_the_same_total(settings, group_by):
    summary = db.summarize(settings.database_path, 1, group_by)
    assert summary["total"] == db.find_expenses(settings.database_path, 1)["matching_total"]
    assert summary["total"] == pytest.approx(sum(g["total"] for g in summary["groups"]))


def test_summary_shows_how_much_a_bill_varies(settings):
    groups = db.summarize(settings.database_path, 1, "merchant", category="Utilities")["groups"]
    by_name = {g["group"]: g for g in groups}
    fixed, variable = by_name["FibreFast"], by_name["Northlight Energy"]
    assert fixed["smallest"] == fixed["average"] == fixed["largest"] == 39.90
    assert variable["smallest"] < variable["average"] < variable["largest"]


def test_search_text_is_not_sql(settings):
    for text in ("' OR 1=1 --", "%", "_"):
        assert db.find_expenses(settings.database_path, 1, search=text)["matching_count"] == 0


def test_tool_connections_cannot_write(settings):
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        with db.connect(settings.database_path) as conn:
            conn.execute("DELETE FROM expenses")
