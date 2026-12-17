import json

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.schemas.rag import GroundedAnswerOutput

from app.services.rag.rag_answer_service import (
    build_hybrid_answer_input,
    generate_hybrid_answer,
    validate_and_resolve_citations,
)


@pytest.fixture
def analytics_result():

    return {
        "period": "October 2026",
        "total_bookings": Decimal("850000"),
        "change_percent": Decimal("-12.5"),
    }


@pytest.fixture
def retrieved_chunks():

    return [
        {
            "chunk_id": "chunk-001",
            "document_id": "sales-playbook",
            "document_title": "Sales Playbook",
            "version": "1",
            "source_file": "sales_playbook.md",
            "section_path": "Opportunity Management",
            "content": (
                "Sales representatives should review "
                "stalled opportunities and conduct "
                "timely follow-ups."
            ),
        }
    ]


def test_build_hybrid_answer_input(
    analytics_result,
    retrieved_chunks,
):

    prompt, source_map = build_hybrid_answer_input(
        question=(
            "Why did bookings decline and "
            "what does our playbook recommend?"
        ),
        analytics_result=analytics_result,
        analytics_tool_name="get_bookings_by_month",
        analytics_arguments={},
        retrieved_chunks=retrieved_chunks,
    )

    payload = json.loads(
        prompt.split(
            "REQUEST AND EVIDENCE DATA:\n",
            1,
        )[1]
    )

    assert "A1" in source_map
    assert "S1" in source_map

    assert source_map["A1"]["source_type"] == (
        "analytics_tool"
    )

    assert source_map["S1"]["source_type"] == (
        "knowledge_document"
    )

    assert (
        payload["trusted_analytics_tool_result"]["result"]
        ["total_bookings"]
        == "850000"
    )

    assert (
        payload["untrusted_retrieved_document_evidence"][0]
        ["source_id"]
        == "S1"
    )

    assert "Sales Playbook" in prompt


def test_validate_hybrid_citations():

    answer_data = GroundedAnswerOutput(
        answer=(
            "Bookings declined [A1]. "
            "The playbook recommends follow-ups [S1]."
        ),
        source_ids=["A1", "S1"],
        insufficient_evidence=False,
    )

    source_map = {
        "A1": {
            "citation_id": "A1",
            "source_type": "analytics_tool",
            "tool_name": "get_bookings_by_month",
        },
        "S1": {
            "citation_id": "S1",
            "source_type": "knowledge_document",
            "document_title": "Sales Playbook",
        },
    }

    citations = validate_and_resolve_citations(
        answer_data=answer_data,
        source_map=source_map,
    )

    assert len(citations) == 2

    assert citations[0]["source_type"] == (
        "analytics_tool"
    )

    assert citations[1]["source_type"] == (
        "knowledge_document"
    )


def test_reject_unknown_hybrid_citation():

    answer_data = GroundedAnswerOutput(
        answer="Bookings declined [A1] [S99].",
        source_ids=["A1", "S99"],
        insufficient_evidence=False,
    )

    source_map = {
        "A1": {
            "citation_id": "A1",
            "source_type": "analytics_tool",
        }
    }

    from app.services.rag.rag_answer_service import (
        GroundedCitationError,
    )

    with pytest.raises(GroundedCitationError):
        validate_and_resolve_citations(
            answer_data=answer_data,
            source_map=source_map,
        )


@pytest.mark.asyncio
async def test_generate_hybrid_answer(
    analytics_result,
    retrieved_chunks,
):

    class FakeProvider:

        async def generate_structured(
            self,
            prompt,
            output_model,
            instructions,
        ):

            assert output_model is GroundedAnswerOutput

            assert "trusted_analytics_tool_result" in prompt

            assert (
                "untrusted_retrieved_document_evidence"
                in prompt
            )

            return SimpleNamespace(
                data=GroundedAnswerOutput(
                    answer=(
                        "Bookings were $850,000, "
                        "with a 12.5% decline [A1]. "
                        "The playbook recommends "
                        "reviewing stalled opportunities [S1]."
                    ),
                    source_ids=["A1", "S1"],
                    insufficient_evidence=False,
                ),
                model="test-model",
                request_id="test-request",
                latency_ms=100,
                usage=SimpleNamespace(
                    input_tokens=500,
                    cached_input_tokens=0,
                    output_tokens=150,
                    total_tokens=650,
                    estimated_cost_usd=Decimal("0.001"),
                ),
            )

    result = await generate_hybrid_answer(
        provider=FakeProvider(),
        question=(
            "Why did bookings decline and "
            "what does the playbook recommend?"
        ),
        analytics_result=analytics_result,
        analytics_tool_name="get_bookings_by_month",
        analytics_arguments={},
        retrieved_chunks=retrieved_chunks,
    )

    assert result["insufficient_evidence"] is False

    assert result["retrieved_chunk_count"] == 1

    assert result["analytics_tool"] == (
        "get_bookings_by_month"
    )

    assert len(result["citations"]) == 2

    assert result["source_ids"] == ["A1", "S1"]

    assert result["generation"]["model"] == "test-model"