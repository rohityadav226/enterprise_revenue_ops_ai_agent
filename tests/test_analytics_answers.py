from app.agents.graphs.analytics_graph import (
    build_pipeline_stage_answer,
)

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