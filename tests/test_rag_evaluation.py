import pytest

from app.services.rag.evaluation_service import (
    evaluate_retrieval,
    evaluate_required_facts,
    evaluate_citations,
    build_evaluation_summary,
)


def make_chunk(document_id):

    return {
        "document_id": document_id,
    }


def test_retrieval_metrics_calculate_correctly():

    retrieved = [
        make_chunk("NXF-OTHER-001"),
        make_chunk("NXF-PRICE-POL-001"),
        make_chunk("NXF-ACCT-GUIDE-001"),
        make_chunk("NXF-PRICE-POL-001"),
    ]

    result = evaluate_retrieval(
        retrieved_chunks=retrieved,
        relevant_document_ids=[
            "NXF-PRICE-POL-001",
            "NXF-ACCT-GUIDE-001",
        ],
        top_k=5,
    )

    assert result["hit_at_k"] == 1

    assert result["precision_at_k"] == pytest.approx(2 / 3)

    assert result["recall_at_k"] == 1.0

    # First relevant chunk appears at rank 2.
    assert result["reciprocal_rank"] == 0.5

    assert result["first_relevant_rank"] == 2


def test_retrieval_metrics_handle_no_matches():

    retrieved = [
        make_chunk("NXF-OTHER-001"),
        make_chunk("NXF-OTHER-002"),
    ]

    result = evaluate_retrieval(
        retrieved_chunks=retrieved,
        relevant_document_ids=[
            "NXF-PRICE-POL-001"
        ],
        top_k=5,
    )

    assert result["hit_at_k"] == 0

    assert result["precision_at_k"] == 0.0

    assert result["recall_at_k"] == 0.0

    assert result["reciprocal_rank"] == 0.0


def test_retrieval_metrics_handle_unanswerable_questions():

    result = evaluate_retrieval(
        retrieved_chunks=[
            make_chunk("NXF-OTHER-001")
        ],
        relevant_document_ids=[],
        top_k=5,
    )

    assert result["applicable"] is False

    assert result["unexpected_retrieved_document_count"] == 1


def test_required_fact_coverage():

    answer = (
        "Discounts above 20 percent require "
        "approval from the sales leader."
    )

    result = evaluate_required_facts(
        answer=answer,
        required_fact_groups=[
            ["sales leader"],
            ["20 percent", "20%"],
        ],
    )

    assert result["coverage"] == 1.0

    assert result["matched_groups"] == 2


def test_required_fact_coverage_detects_missing_facts():

    answer = (
        "Discounts above 20 percent require "
        "approval."
    )

    result = evaluate_required_facts(
        answer=answer,
        required_fact_groups=[
            ["sales leader"],
            ["20 percent", "20%"],
        ],
    )

    assert result["coverage"] == 0.5

    assert result["matched_groups"] == 1


def test_citation_relevance():

    citations = [
        {
            "citation_id": "S1",
            "document_id": "NXF-PRICE-POL-001",
        },
        {
            "citation_id": "S2",
            "document_id": "NXF-OTHER-001",
        },
    ]

    result = evaluate_citations(
        citations=citations,
        relevant_document_ids=[
            "NXF-PRICE-POL-001"
        ],
        answerable=True,
    )

    assert result["citation_precision"] == 0.5

    assert result["citation_coverage"] == 1.0


def test_unanswerable_question_requires_abstention():

    result = evaluate_citations(
        citations=[],
        relevant_document_ids=[],
        answerable=False,
    )

    assert result["correct_abstention_without_citation"] is True


def test_aggregate_evaluation_summary():

    results = [
        {
            "answerable": True,
            "retrieval": {
                "applicable": True,
                "hit_at_k": 1,
                "precision_at_k": 1.0,
                "recall_at_k": 1.0,
                "reciprocal_rank": 1.0,
            },
            "required_fact_coverage": {
                "applicable": True,
                "coverage": 1.0,
            },
            "citations": {
                "applicable": True,
                "citation_precision": 1.0,
                "citation_coverage": 1.0,
            },
            "insufficient_evidence": False,
        },
        {
            "answerable": False,
            "retrieval": {
                "applicable": False,
            },
            "required_fact_coverage": {
                "applicable": False,
            },
            "citations": {
                "applicable": True,
                "correct_abstention_without_citation": True,
            },
            "insufficient_evidence": True,
        },
    ]

    summary = build_evaluation_summary(results)

    assert summary["total_cases"] == 2

    assert summary["answerable_cases"] == 1

    assert summary["unanswerable_cases"] == 1

    assert summary["retrieval"]["hit_rate_at_k"] == 1.0

    assert summary["answer"]["required_fact_coverage"] == 1.0

    assert summary["unsupported_questions"]["abstention_accuracy"] == 1.0