import pytest

from app.agents.intent_classifier import classify_user_intent
from app.agents.graphs.analytics_graph import (
    build_pipeline_stage_answer,
)


@pytest.mark.parametrize(
    "question",
    [
        "Break that pipeline down by stage.",
        "Show the pipeline by stage.",
        "Show pipeline distribution by stage in the South.",
        "Show me the stage breakdown of our pipeline.",
    ],
)
def test_pipeline_stage_analytics_classification(question):
    result = classify_user_intent(question)

    assert result.intent == "pipeline_stage_analytics"
    assert result.requires_knowledge is False


def test_pipeline_overview_classification():
    result = classify_user_intent(
        "Show me the North pipeline."
    )

    assert result.intent == "pipeline_analytics"


def test_pipeline_stage_classification_takes_precedence():
    result = classify_user_intent(
        "Break the North pipeline down by stage."
    )

    assert result.intent == "pipeline_stage_analytics"


def test_bookings_classification():
    result = classify_user_intent(
        "Show me our bookings last month."
    )

    assert result.intent == "bookings_analytics"


def test_account_classification():
    result = classify_user_intent(
        "Show me our customer accounts."
    )

    assert result.intent == "account_analytics"


def test_knowledge_question_classification():
    result = classify_user_intent(
        "What does our discount approval policy say?"
    )

    assert result.intent == "knowledge_question"
    assert result.requires_knowledge is True

def test_highest_weighted_pipeline_by_stage():
    result = classify_user_intent(
        "Which stage in the North pipeline "
        "has the highest weighted pipeline value?"
    )

    assert result.intent == "pipeline_stage_analytics"
    assert result.requires_knowledge is False

@pytest.mark.parametrize(
    "question",
    [
        "Which stage has the highest weighted pipeline?",
        "Which stage contributes the most to our pipeline?",
        "Which stage has the lowest pipeline value?",
        "Compare pipeline value across stages.",
    ],
)
def test_pipeline_stage_comparison_classification(question):
    result = classify_user_intent(question)

    assert result.intent == "pipeline_stage_analytics"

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


