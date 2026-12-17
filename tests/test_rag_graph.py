import pytest

from app.agents.graphs.analytics_graph import (
    create_rag_execution_node,
)

from app.services.rag.access_control import (
    create_document_access_context,
)


@pytest.mark.asyncio
async def test_rag_node_retrieves_documents(monkeypatch):

    expected_chunks = [
        {
            "chunk_id": "test-chunk-001",
            "document_id": "test-policy",
            "document_title": "Sales Policy",
            "content": "Sales leader approval is required.",
        }
    ]

    captured = {}

    async def fake_semantic_search(**kwargs):

        captured.update(kwargs)

        return expected_chunks

    import app.agents.graphs.analytics_graph as graph_module

    monkeypatch.setattr(
        graph_module,
        "semantic_search",
        fake_semantic_search,
    )

    access_context = create_document_access_context(
        subject_id=101,
        role_names=["revops_analyst"],
    )

    node = create_rag_execution_node(
        db=object(),
        embedding_service=object(),
        access_context=access_context,
    )

    result = await node({
        "normalized_question": (
            "What does our sales policy say?"
        )
    })

    assert result["retrieved_chunks"] == expected_chunks

    assert result["status"] == "rag_retrieved"

    assert result["execution_steps"] == [
        "retrieve_knowledge"
    ]

    assert captured["query"] == (
        "What does our sales policy say?"
    )

    assert captured["top_k"] == 5

    assert captured["access_context"] is access_context

@pytest.mark.asyncio
async def test_rag_node_handles_empty_results(monkeypatch):

    async def fake_semantic_search(**kwargs):
        return []

    import app.agents.graphs.analytics_graph as graph_module

    monkeypatch.setattr(
        graph_module,
        "semantic_search",
        fake_semantic_search,
    )

    access_context = create_document_access_context(
        subject_id=101,
        role_names=["revops_analyst"],
    )

    node = create_rag_execution_node(
        db=object(),
        embedding_service=object(),
        access_context=access_context,
    )

    result = await node({
        "normalized_question": (
            "What is our annual marketing budget?"
        )
    })

    assert result["retrieved_chunks"] == []

    assert result["status"] == "no_relevant_documents"

@pytest.mark.asyncio
async def test_rag_node_requires_access_context():

    node = create_rag_execution_node(
        db=object(),
        embedding_service=object(),
        access_context=None,
    )

    with pytest.raises(
        PermissionError,
        match="Document access context is required",
    ):

        await node({
            "normalized_question": "Show sales policies."
        })