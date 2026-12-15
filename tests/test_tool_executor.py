from datetime import date
from decimal import Decimal

import pytest

from pydantic import ValidationError

from app.services.llm import tool_executor


def test_pipeline_tool_dispatch(monkeypatch):

    captured = {}

    def fake_service(db, filters):
        captured["filters"] = filters
        return {"open_pipeline": Decimal("7500000.00")}

    monkeypatch.setattr(
        tool_executor.pipeline_analytics_service,
        "get_pipeline_overview",
        fake_service,
    )

    result = tool_executor.execute_revops_tool(
        db=object(),
        tool_name="get_pipeline_overview",
        arguments={"region": "North"},
    )

    assert captured["filters"].region == "North"
    assert result["open_pipeline"] == "7500000.00"


def test_booking_tool_dispatch(monkeypatch):

    captured = {}

    def fake_service(db, filters):
        captured["filters"] = filters
        return {"total_bookings": Decimal("125000.50")}

    monkeypatch.setattr(
        tool_executor.booking_analytics_service,
        "get_bookings_by_month",
        fake_service,
    )

    result = tool_executor.execute_revops_tool(
        db=object(),
        tool_name="get_bookings_by_month",
        arguments={
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
            "region": "North",
            "owner_id": 1,
        },
    )

    filters = captured["filters"]

    assert filters.start_at.date() == date(2026, 1, 1)
    assert filters.end_at.date() == date(2026, 2, 1)
    assert filters.start_at.utcoffset().total_seconds() == 19800
    assert filters.region == "North"
    assert filters.owner_id == 1

    assert result["total_bookings"] == "125000.50"


def test_account_tool_dispatch(monkeypatch):

    captured = {}

    def fake_service(db, filters):
        captured["filters"] = filters
        return [{"account_status": "customer"}]

    monkeypatch.setattr(
        tool_executor.account_analytics_service,
        "get_account_summaries",
        fake_service,
    )

    result = tool_executor.execute_revops_tool(
        db=object(),
        tool_name="get_account_summaries",
        arguments={
            "region": "North",
            "owner_id": 1,
            "account_status": "customer",
        },
    )

    assert captured["filters"].region == "North"
    assert captured["filters"].owner_id == 1
    assert captured["filters"].account_status == "customer"
    assert result[0]["account_status"] == "customer"


def test_sales_performance_tool_dispatch(monkeypatch):

    captured = {}

    def fake_service(db, filters):
        captured["filters"] = filters
        return [{"owner_id": 1, "win_rate": Decimal("0.45")}]

    monkeypatch.setattr(
        tool_executor.sales_performance_service,
        "get_win_rate_by_owner",
        fake_service,
    )

    result = tool_executor.execute_revops_tool(
        db=object(),
        tool_name="get_win_rate_by_owner",
        arguments={
            "start_date": "2026-01-01",
            "end_date": "2026-03-31",
            "region": "North",
            "owner_id": None,
            "product_ids": [1, 2],
        },
    )

    filters = captured["filters"]

    assert filters.region == "North"
    assert filters.product_ids == (1, 2)
    assert filters.start_at.date() == date(2026, 1, 1)
    assert filters.end_at.date() == date(2026, 4, 1)
    assert result[0]["win_rate"] == "0.45"


def test_salesperson_quota_tool_dispatch(monkeypatch):

    captured = {}

    def fake_service(db, filters):
        captured["filters"] = filters
        return {"attainment": Decimal("85.50")}

    monkeypatch.setattr(
        tool_executor.sales_target_analytics_service,
        "get_salesperson_performance",
        fake_service,
    )

    result = tool_executor.execute_revops_tool(
        db=object(),
        tool_name="get_salesperson_performance",
        arguments={
            "period_start": "2026-01-01",
            "period_end": "2026-12-31",
            "region": "North",
            "owner_id": 1,
        },
    )

    filters = captured["filters"]

    assert filters.period_start == date(2026, 1, 1)
    assert filters.period_end == date(2026, 12, 31)
    assert filters.region == "North"
    assert filters.owner_id == 1
    assert result["attainment"] == "85.50"


def test_invalid_booking_date_range_is_rejected():

    with pytest.raises(ValidationError):

        tool_executor.execute_revops_tool(
            db=object(),
            tool_name="get_bookings_by_month",
            arguments={
                "start_date": "2026-02-01",
                "end_date": "2026-01-01",
                "region": None,
                "owner_id": None,
            },
        )


def test_invalid_account_status_is_rejected():

    with pytest.raises(ValidationError):

        tool_executor.execute_revops_tool(
            db=object(),
            tool_name="get_account_summaries",
            arguments={
                "region": None,
                "owner_id": None,
                "account_status": "unknown",
            },
        )


def test_unknown_tool_is_rejected():

    with pytest.raises(ValueError, match="Unknown tool"):

        tool_executor.execute_revops_tool(
            db=object(),
            tool_name="execute_arbitrary_sql",
            arguments={},
        )


def test_nested_decimal_serialization():

    result = tool_executor.make_json_safe({
        "summary": {
            "bookings": Decimal("125000.50"),
        },
        "items": [
            {"value": Decimal("500.25")},
        ],
    })

    assert result == {
        "summary": {
            "bookings": "125000.50",
        },
        "items": [
            {"value": "500.25"},
        ],
    }