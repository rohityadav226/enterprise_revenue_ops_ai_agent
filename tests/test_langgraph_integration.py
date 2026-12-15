import pytest

from app.agents.graphs import analytics_graph


@pytest.fixture
def mock_executor(monkeypatch):

    calls = []

    def fake_execute_revops_tool(db, tool_name, arguments):

        calls.append({
            "db": db,
            "tool_name": tool_name,
            "arguments": arguments,
        })

        return {
            "test_result": True,
            "tool": tool_name,
        }

    monkeypatch.setattr(
        analytics_graph,
        "execute_revops_tool",
        fake_execute_revops_tool,
    )

    return calls


@pytest.mark.parametrize(
    "question, expected_intent, expected_tool, arguments",
    [
        (
            "Show me the North pipeline.",
            "pipeline_analytics",
            "get_pipeline_overview",
            {"region": "North"},
        ),
        (
            "What did we book last month?",
            "bookings_analytics",
            "get_bookings_by_month",
            {
                "start_date": "2026-11-01",
                "end_date": "2026-11-30",
                "region": None,
                "owner_id": None,
            },
        ),
        (
            "Show me our customer accounts.",
            "account_analytics",
            "get_account_summaries",
            {
                "region": None,
                "owner_id": None,
                "account_status": "customer",
            },
        ),
        (
            "Show me the sales win rate by rep.",
            "sales_performance",
            "get_win_rate_by_owner",
            {
                "start_date": None,
                "end_date": None,
                "region": None,
                "owner_id": None,
                "product_ids": [],
            },
        ),
        (
            "Which reps are below quota?",
            "sales_target_analytics",
            "get_salesperson_performance",
            {
                "period_start": "2026-01-01",
                "period_end": "2026-12-31",
                "region": None,
                "owner_id": None,
            },
        ),
    ],
)
def test_analytics_intent_executes_correct_tool(
    mock_executor,
    question,
    expected_intent,
    expected_tool,
    arguments,
):

    db = object()

    graph = analytics_graph.build_day38_graph(db)

    result = graph.invoke(
        analytics_graph.create_initial_state(
            question=question,
            tool_arguments=arguments,
        )
    )

    assert result["intent"] == expected_intent
    assert result["tool_name"] == expected_tool
    assert result["status"] == "completed"

    assert result["analytics_result"]["tool"] == expected_tool

    assert len(mock_executor) == 1
    assert mock_executor[0]["db"] is db


def test_destructive_request_does_not_execute_tool(
    mock_executor,
):

    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = graph.invoke(
        analytics_graph.create_initial_state(
            "Delete the inactive accounts."
        )
    )

    assert result["intent"] == "destructive_request"
    assert result["status"] == "blocked"
    assert len(mock_executor) == 0


def test_unsupported_request_does_not_execute_tool(
    mock_executor,
):

    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = graph.invoke(
        analytics_graph.create_initial_state(
            "What is the weather tomorrow?"
        )
    )

    assert result["intent"] == "unsupported_request"
    assert result["status"] == "unsupported"
    assert len(mock_executor) == 0


def test_execution_trace_for_pipeline(
    mock_executor,
):

    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = graph.invoke(
        analytics_graph.create_initial_state(
            question="Show me the North pipeline.",
            tool_arguments={"region": "North"},
        )
    )

    assert result["execution_steps"] == [
        "normalize_question",
        "classify_intent",
        "execute_analytics_tool",
    ]