from app.agents.graphs.analytics_graph import (
    build_pipeline_stage_answer,
)

from app.agents.analytics_answer_builder import build_analytics_answer

def test_pipeline_stage_answer_returns_stage_breakdown():

    analytics_result = [
        {
            "stage": "qualification",
            "opportunity_count": 1,
            "pipeline_value": "4640000.00",
            "weighted_pipeline": "464000.00",
            "pipeline_value_pct": "14.79",
        },
        {
            "stage": "discovery",
            "opportunity_count": 2,
            "pipeline_value": "6630000.00",
            "weighted_pipeline": "1989000.00",
            "pipeline_value_pct": "21.13",
        },
        {
            "stage": "proposal",
            "opportunity_count": 2,
            "pipeline_value": "10500000.00",
            "weighted_pipeline": "6300000.00",
            "pipeline_value_pct": "33.47",
        },
        {
            "stage": "negotiation",
            "opportunity_count": 1,
            "pipeline_value": "9600000.00",
            "weighted_pipeline": "8160000.00",
            "pipeline_value_pct": "30.60",
        },
    ]

    answer = build_pipeline_stage_answer(
        question="Show me the pipeline breakdown by stage.",
        analytics_result=analytics_result,
    )

    assert "Qualification" in answer
    assert "Discovery" in answer
    assert "Proposal" in answer
    assert "Negotiation" in answer
    assert "14.79%" in answer
    assert "33.47%" in answer


def test_pipeline_stage_answer_handles_empty_results():

    answer = build_pipeline_stage_answer(
        question="Show pipeline by stage.",
        analytics_result=[],
    )

    assert "No open pipeline opportunities" in answer

from app.agents.analytics_answer_builder import (
    build_analytics_answer,
    build_pipeline_stage_answer,
)


def test_pipeline_stage_answer_identifies_lowest_pipeline():
    result = [
        {
            "stage": "qualification",
            "pipeline_value": "1000.00",
            "weighted_pipeline": "200.00",
            "opportunity_count": 1,
            "pipeline_value_pct": "10.00",
        },
        {
            "stage": "proposal",
            "pipeline_value": "5000.00",
            "weighted_pipeline": "3000.00",
            "opportunity_count": 2,
            "pipeline_value_pct": "50.00",
        },
    ]

    answer = build_pipeline_stage_answer(
        question="Which stage has the lowest pipeline value?",
        analytics_result=result,
    )

    assert "Qualification has the lowest pipeline value" in answer
    assert "1,000" in answer
    assert "Proposal" in answer


def test_pipeline_overview_answer_formats_metrics():
    answer = build_analytics_answer(
        question="Show the pipeline.",
        tool_name="get_pipeline_overview",
        analytics_result={
            "open_opportunity_count": 6,
            "open_pipeline": "31370000.00",
            "weighted_pipeline": "16913000.00",
            "average_opportunity_value": "5228333.33",
            "weighted_probability_pct": "53.91",
        },
    )

    assert "6 opportunities" in answer
    assert "31,370,000" in answer
    assert "16,913,000" in answer
    assert "53.91%" in answer


def test_bookings_answer_keeps_currencies_separate():
    answer = build_analytics_answer(
        question="Show bookings by month.",
        tool_name="get_bookings_by_month",
        analytics_result=[
            {
                "month": "2026-11-01T00:00:00",
                "currency_code": "INR",
                "booking_count": 2,
                "total_bookings": "100000.00",
                "average_booking_size": "50000.00",
            },
            {
                "month": "2026-11-01T00:00:00",
                "currency_code": "USD",
                "booking_count": 1,
                "total_bookings": "1000.00",
                "average_booking_size": "1000.00",
            },
        ],
    )

    assert "INR" in answer
    assert "USD" in answer
    assert "100,000" in answer
    assert "1,000" in answer


def test_account_answer_includes_account_metrics():
    answer = build_analytics_answer(
        question="Show customer accounts.",
        tool_name="get_account_summaries",
        analytics_result=[
            {
                "account_id": 10,
                "company_name": "Acme Systems",
                "account_status": "customer",
                "currency_code": "INR",
                "open_opportunity_count": 2,
                "open_pipeline": "500000.00",
                "total_bookings": "200000.00",
                "contact_count": 3,
                "completed_activity_count": 4,
            }
        ],
    )

    assert "1 accounts" in answer
    assert "Acme Systems" in answer
    assert "500,000" in answer
    assert "3 contacts" in answer


def test_win_rate_answer_ranks_lowest_when_requested():
    answer = build_analytics_answer(
        question="Which rep has the lowest win rate?",
        tool_name="get_win_rate_by_owner",
        analytics_result=[
            {
                "owner_id": 1,
                "owner_name": "Alex",
                "closed_won": 8,
                "closed_lost": 2,
                "total_closed": 10,
                "win_rate_pct": "80.00",
            },
            {
                "owner_id": 2,
                "owner_name": "Sam",
                "closed_won": 2,
                "closed_lost": 8,
                "total_closed": 10,
                "win_rate_pct": "20.00",
            },
        ],
    )

    assert answer.index("Sam") < answer.index("Alex")


def test_quota_answer_only_lists_reps_below_quota_when_asked():
    answer = build_analytics_answer(
        question="Which reps are below quota?",
        tool_name="get_salesperson_performance",
        analytics_result=[
            {
                "user_id": 1,
                "owner_name": "Alex",
                "currency_code": "INR",
                "period_start": "2026-01-01",
                "period_end": "2026-12-31",
                "target_amount": "1000000.00",
                "actual_bookings": "800000.00",
                "quota_attainment_pct": "80.00",
                "remaining_to_target": "200000.00",
                "over_target_amount": "0.00",
            },
            {
                "user_id": 2,
                "owner_name": "Sam",
                "currency_code": "INR",
                "period_start": "2026-01-01",
                "period_end": "2026-12-31",
                "target_amount": "1000000.00",
                "actual_bookings": "1200000.00",
                "quota_attainment_pct": "120.00",
                "remaining_to_target": "0.00",
                "over_target_amount": "200000.00",
            },
        ],
    )

    assert "Alex" in answer
    assert "Sam" not in answer
    assert "80%" in answer

def test_pipeline_stage_answer_identifies_highest_weighted_pipeline():

    analytics_result = [
        {
            "stage": "qualification",
            "opportunity_count": 1,
            "pipeline_value": "4640000.00",
            "weighted_pipeline": "464000.00",
            "pipeline_value_pct": "14.79",
        },
        {
            "stage": "discovery",
            "opportunity_count": 2,
            "pipeline_value": "6630000.00",
            "weighted_pipeline": "1989000.00",
            "pipeline_value_pct": "21.13",
        },
        {
            "stage": "proposal",
            "opportunity_count": 2,
            "pipeline_value": "10500000.00",
            "weighted_pipeline": "6300000.00",
            "pipeline_value_pct": "33.47",
        },
        {
            "stage": "negotiation",
            "opportunity_count": 1,
            "pipeline_value": "9600000.00",
            "weighted_pipeline": "8160000.00",
            "pipeline_value_pct": "30.60",
        },
    ]

    answer = build_pipeline_stage_answer(
        question="Which stage has the highest weighted pipeline?",
        analytics_result=analytics_result,
    )

    assert "Negotiation" in answer
    assert "8,160,000" in answer
    assert "1,860,000" in answer
    assert "Proposal" in answer
