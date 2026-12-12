import json

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.schemas.rag import GroundedAnswerOutput

from app.services.rag.rag_answer_service import (
    build_grounded_answer_input,
    validate_and_resolve_citations,
    generate_grounded_answer,
    GroundedCitationError,
)


def make_chunk():

    return {
        "chunk_id": "NXF-PRICE-POL-001:v1.0:chunk-0003",
        "document_id": "NXF-PRICE-POL-001",
        "document_title": "Pricing and Discount Approval Policy",
        "document_type": "pricing_policy",
        "version": "1.0",
        "source_file": "pricing_and_discount_policy.md",
        "section_path": "Discount Approval",
        "content": (
            "Discounts above 20 percent require "
            "sales leader approval."
        ),
        "classification": "confidential_internal",
        "similarity_score": 0.92,
        "cosine_distance": 0.08,
    }


def test_prompt_assigns_source_reference():

    chunks = [make_chunk()]

    prompt, source_map = build_grounded_answer_input(
        question="Who approves large discounts?",
        retrieved_chunks=chunks,
    )

    marker = "REQUEST AND EVIDENCE DATA:\n"

    assert marker in prompt

    json_payload = prompt.split(
        marker,
        1,
    )[1]

    payload = json.loads(json_payload)

    assert payload["user_question"] == (
        "Who approves large discounts?"
    )

    assert "untrusted_retrieved_evidence" in payload

    evidence = payload["untrusted_retrieved_evidence"]

    assert evidence[0]["source_id"] == "S1"

    assert source_map["S1"]["document_id"] == (
        "NXF-PRICE-POL-001"
    )


def test_valid_citation_is_resolved():

    chunk = make_chunk()

    _, source_map = build_grounded_answer_input(
        question="Who approves large discounts?",
        retrieved_chunks=[chunk],
    )

    answer = GroundedAnswerOutput(
        answer=(
            "Sales leader approval is required. [S1]"
        ),
        source_ids=["S1"],
        insufficient_evidence=False,
    )

    citations = validate_and_resolve_citations(
        answer_data=answer,
        source_map=source_map,
    )

    assert len(citations) == 1

    assert citations[0]["citation_id"] == "S1"

    assert citations[0]["chunk_id"] == chunk["chunk_id"]

    assert citations[0]["source_file"] == (
        "pricing_and_discount_policy.md"
    )


def test_unknown_citation_is_rejected():

    _, source_map = build_grounded_answer_input(
        question="Who approves large discounts?",
        retrieved_chunks=[make_chunk()],
    )

    answer = GroundedAnswerOutput(
        answer="Sales leader approval is required. [S99]",
        source_ids=["S99"],
        insufficient_evidence=False,
    )

    with pytest.raises(
        GroundedCitationError,
        match="Unknown citation IDs",
    ):

        validate_and_resolve_citations(
            answer_data=answer,
            source_map=source_map,
        )


def test_inline_markers_must_match_declared_sources():

    _, source_map = build_grounded_answer_input(
        question="Who approves large discounts?",
        retrieved_chunks=[make_chunk()],
    )

    answer = GroundedAnswerOutput(
        answer="Sales leader approval is required.",
        source_ids=["S1"],
        insufficient_evidence=False,
    )

    with pytest.raises(
        GroundedCitationError,
        match="do not match",
    ):

        validate_and_resolve_citations(
            answer_data=answer,
            source_map=source_map,
        )


def test_insufficient_evidence_has_no_citations():

    _, source_map = build_grounded_answer_input(
        question="What is our annual marketing budget?",
        retrieved_chunks=[make_chunk()],
    )

    answer = GroundedAnswerOutput(
        answer=(
            "The available evidence does not establish "
            "the annual marketing budget."
        ),
        source_ids=[],
        insufficient_evidence=True,
    )

    citations = validate_and_resolve_citations(
        answer_data=answer,
        source_map=source_map,
    )

    assert citations == []


class FakeProvider:

    def __init__(self, answer):

        self.answer = answer
        self.calls = 0

    async def generate_structured(self, **kwargs):

        self.calls += 1

        assert kwargs["output_model"] is GroundedAnswerOutput

        return SimpleNamespace(
            data=self.answer,
            model="test-model",
            request_id="test-request",
            latency_ms=100,
            usage=SimpleNamespace(
                input_tokens=100,
                cached_input_tokens=0,
                output_tokens=40,
                total_tokens=140,
                estimated_cost_usd=Decimal("0.001"),
            ),
        )


@pytest.mark.asyncio
async def test_generate_grounded_answer_returns_verified_sources():

    from app.services.rag.rag_answer_service import (
        generate_grounded_answer,
    )

    provider = FakeProvider(
        GroundedAnswerOutput(
            answer="Sales leader approval is required. [S1]",
            source_ids=["S1"],
            insufficient_evidence=False,
        )
    )

    result = await generate_grounded_answer(
        provider=provider,
        question="Who approves large discounts?",
        retrieved_chunks=[make_chunk()],
    )

    assert result["insufficient_evidence"] is False

    assert "S1" in result["answer"]

    assert result["citations"][0]["document_id"] == (
        "NXF-PRICE-POL-001"
    )

    assert result["generation"]["usage"]["total_tokens"] == 140

    assert provider.calls == 1


@pytest.mark.asyncio
async def test_no_retrieved_evidence_skips_llm():

    from app.services.rag.rag_answer_service import (
        generate_grounded_answer,
    )

    provider = FakeProvider(None)

    result = await generate_grounded_answer(
        provider=provider,
        question="What is our marketing budget?",
        retrieved_chunks=[],
    )

    assert result["insufficient_evidence"] is True

    assert result["citations"] == []

    assert result["generation"] is None

    assert provider.calls == 0