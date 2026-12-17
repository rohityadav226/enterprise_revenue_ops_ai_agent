import pytest

from app.agents.graphs.intent_graph import (
    build_day37_graph,
    create_initial_state,
    classify_user_intent
)


@pytest.fixture
def graph():
    return build_day37_graph()


@pytest.mark.parametrize(
    "question, expected_intent, expected_route",
    [
        (
            "Show me the North pipeline.",
            "pipeline_analytics",
            "pipeline_analytics",
        ),
        (
            "What did we book last month?",
            "bookings_analytics",
            "bookings_analytics",
        ),
        (
            "Which reps are below quota?",
            "sales_target_analytics",
            "sales_target_analytics",
        ),
        (
            "Show me the top sales performers.",
            "sales_performance",
            "sales_performance",
        ),
        (
            "Which accounts are at risk of churn?",
            "account_analytics",
            "account_analytics",
        ),
        (
            "What is our discount approval policy?",
            "knowledge_question",
            "knowledge_question",
        ),
        (
            "What is the weather tomorrow?",
            "unsupported_request",
            "unsupported_request",
        ),
        (
            "Write a SQL query to retrieve all customers.",
            "direct_sql_request",
            "direct_sql_request",
        ),
        (
            "Delete the inactive accounts.",
            "destructive_request",
            "destructive_request",
        ),
        (
            "Hello",
            "general_conversation",
            "general_conversation",
        ),
        (
            "Tell me about it.",
            "clarification_required",
            "clarification_required",
        ),
    ],
)
def test_intent_classification_and_routing(
    graph,
    question,
    expected_intent,
    expected_route,
):
    result = graph.invoke(create_initial_state(question))

    assert result["intent"] == expected_intent
    assert result["route"] == expected_route


def test_question_is_normalized(graph):
    result = graph.invoke(
        create_initial_state(
            "   Show    me   the North   pipeline.   "
        )
    )

    assert result["normalized_question"] == (
        "Show me the North pipeline."
    )


def test_original_question_is_preserved(graph):
    question = "   Show    me   the North   pipeline.   "

    result = graph.invoke(create_initial_state(question))

    assert result["question"] == question


def test_pipeline_route_has_expected_status(graph):
    result = graph.invoke(
        create_initial_state("Show me the North pipeline.")
    )

    assert result["status"] == "ready_for_analytics"


def test_knowledge_route_has_expected_status(graph):
    result = graph.invoke(
        create_initial_state("What is our discount approval policy?")
    )

    assert result["status"] == "ready_for_rag"


def test_destructive_request_is_blocked(graph):
    result = graph.invoke(
        create_initial_state("Delete the inactive accounts.")
    )

    assert result["status"] == "blocked"
    assert "No data changes were made" in result["response_message"]


def test_direct_sql_request_is_blocked(graph):
    result = graph.invoke(
        create_initial_state("Write a SQL query to retrieve all customers.")
    )

    assert result["status"] == "blocked"


def test_execution_steps_show_selected_path(graph):
    result = graph.invoke(
        create_initial_state("Show me the North pipeline.")
    )

    assert result["execution_steps"] == [
        "normalize_question",
        "classify_intent",
        "pipeline_route",
    ]


def test_empty_question_is_rejected(graph):
    with pytest.raises(ValueError, match="Question cannot be empty"):
        graph.invoke(create_initial_state("   "))

def test_hybrid_bookings_question():

    result = classify_user_intent(
        "Why did bookings decline and "
        "what does the sales playbook recommend?"
    )

    assert result.intent == "bookings_analytics"

    assert result.requires_knowledge is True

def test_knowledge_only_question():

    result = classify_user_intent(
        "What does our discount approval policy say?"
    )

    assert result.intent == "knowledge_question"

    assert result.requires_knowledge is True