from datetime import date
from types import SimpleNamespace

import pytest

from sqlalchemy.dialects import postgresql

from app.services.rag.constants import (
    EMBEDDING_DIMENSIONS,
)

from app.services.rag.access_control import (
    create_document_access_context,
    DocumentAccessContext,
)

from app.services.rag.retrieval_service import (
    search_knowledge_chunks,
)


def make_access_context(
    roles=None,
):
    if roles is None:
        roles = ["admin"]

    return create_document_access_context(
        subject_id=102,
        role_names=roles,
    )


class FakeResult:

    def all(self):

        return [
            (
                SimpleNamespace(
                    chunk_id=(
                        "NXF-PRICE-POL-001:"
                        "v1.0:chunk-0001"
                    ),
                    document_id="NXF-PRICE-POL-001",
                    document_title="Pricing Policy",
                    document_type="pricing_policy",
                    version="1.0",
                    source_file="pricing_policy.md",
                    section_path="Discount Approval",
                    classification="confidential_internal",
                    effective_date=date(2026, 1, 1),
                    content=(
                        "Sales leader approval is required."
                    ),
                ),
                0.08,
                0.92,
            )
        ]


class FakeDB:

    def __init__(self):
        self.statement = None

    def execute(self, statement):

        self.statement = statement

        return FakeResult()


def test_semantic_search_returns_similarity_and_source():

    db = FakeDB()

    query_embedding = (
        [0.01] * EMBEDDING_DIMENSIONS
    )

    results = search_knowledge_chunks(
        db=db,
        query_embedding=query_embedding,
        top_k=5,
        access_context=make_access_context(),
    )

    assert len(results) == 1

    assert results[0]["similarity_score"] == 0.92

    assert results[0]["cosine_distance"] == 0.08

    assert results[0]["document_id"] == (
        "NXF-PRICE-POL-001"
    )

    assert results[0]["section_path"] == (
        "Discount Approval"
    )

    assert "Sales leader approval" in (
        results[0]["content"]
    )


def test_search_query_contains_cosine_ordering_and_top_k():

    db = FakeDB()

    search_knowledge_chunks(
        db=db,
        query_embedding=(
            [0.01] * EMBEDDING_DIMENSIONS
        ),
        top_k=5,
        access_context=make_access_context(),
        document_type="pricing_policy",
        classification="confidential_internal",
        tags=["discount-approval"],
    )

    compiled = db.statement.compile(
        dialect=postgresql.dialect()
    )

    sql = str(compiled).lower()

    assert "<=>" in sql
    assert "order by" in sql
    assert "limit" in sql
    assert "allowed_roles @>" in sql
    assert "document_type" in sql
    assert "classification" in sql
    assert "tags @>" in sql


def test_search_rejects_missing_authorized_roles():

    db = FakeDB()

    with pytest.raises(
        ValueError,
        match="Document access context is required",
    ):

        search_knowledge_chunks(
            db=db,
            query_embedding=(
                [0.01] * EMBEDDING_DIMENSIONS
            ),
            top_k=5,
            access_context=None,
        )


def test_search_rejects_empty_access_context_roles():

    db = FakeDB()

    empty_context = DocumentAccessContext(
        subject_id="102",
        roles=frozenset(),
    )

    with pytest.raises(
        ValueError,
        match="Document access context has no roles",
    ):

        search_knowledge_chunks(
            db=db,
            query_embedding=(
                [0.01] * EMBEDDING_DIMENSIONS
            ),
            top_k=5,
            access_context=empty_context,
        )


def test_search_rejects_invalid_top_k():

    db = FakeDB()

    with pytest.raises(
        ValueError,
        match="top_k",
    ):

        search_knowledge_chunks(
            db=db,
            query_embedding=(
                [0.01] * EMBEDDING_DIMENSIONS
            ),
            top_k=0,
            access_context=make_access_context(),
        )


def test_search_rejects_wrong_embedding_dimensions():

    db = FakeDB()

    with pytest.raises(
        ValueError,
        match="1536 dimensions",
    ):

        search_knowledge_chunks(
            db=db,
            query_embedding=[0.1, 0.2, 0.3],
            top_k=5,
            access_context=make_access_context(),
        )


def test_search_rejects_invalid_similarity_threshold():

    db = FakeDB()

    with pytest.raises(
        ValueError,
        match="min_similarity",
    ):

        search_knowledge_chunks(
            db=db,
            query_embedding=(
                [0.01] * EMBEDDING_DIMENSIONS
            ),
            top_k=5,
            access_context=make_access_context(),
            min_similarity=1.5,
        )