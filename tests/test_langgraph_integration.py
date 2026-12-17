import pytest

from app.agents.graphs import analytics_graph
import app.agents.graphs.analytics_graph as graph_module

from datetime import date
from types import SimpleNamespace
from app.schemas.llm import AnalyticsFilterExtraction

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

def filter_extraction(**overrides):
    data = {
        "region": None,
        "start_date": None,
        "end_date": None,
        "period_start": None,
        "period_end": None,
        "account_status": None,
        "salesperson": None,
        "product": None,
    }

    data.update(overrides)

    return AnalyticsFilterExtraction(**data)

class FakeExtractionProvider:

    def __init__(self, data):
        self.data = data
        self.prompt = None
        self.output_model = None

    async def generate_structured(
        self,
        prompt,
        output_model,
        instructions,
    ):
        self.prompt = prompt
        self.output_model = output_model

        return SimpleNamespace(
            data=self.data
        )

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
@pytest.mark.asyncio
async def test_analytics_intent_executes_correct_tool(
    mock_executor,
    question,
    expected_intent,
    expected_tool,
    arguments,
):

    db = object()

    graph = analytics_graph.build_day38_graph(db)

    result = await graph.ainvoke(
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


@pytest.mark.asyncio
async def test_destructive_request_does_not_execute_tool(
    mock_executor,
):

    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            "Delete the inactive accounts."
        )
    )

    assert result["intent"] == "destructive_request"
    assert result["status"] == "blocked"
    assert len(mock_executor) == 0


@pytest.mark.asyncio
async def test_unsupported_request_does_not_execute_tool(
    mock_executor,
):

    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            "What is the weather tomorrow?"
        )
    )

    assert result["intent"] == "unsupported_request"
    assert result["status"] == "unsupported"
    assert len(mock_executor) == 0

@pytest.mark.asyncio
async def test_execution_trace_for_pipeline(
    mock_executor,
):

    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me the North pipeline.",
            tool_arguments={"region": "North"},
        )
    )

    assert result["execution_steps"] == [
        "contextualize_question",
        "normalize_question",
        "classify_intent",
        "extract_analytics_filters",
        "execute_analytics_tool",
        "finalize_response",
    ]



@pytest.mark.asyncio
async def test_hybrid_request_executes_analytics_then_rag(
    mock_executor,
    monkeypatch,
):

    import app.agents.graphs.analytics_graph as graph_module

    from app.services.rag.access_control import (
        create_document_access_context,
    )

    async def fake_semantic_search(**kwargs):

        return [
            {
                "chunk_id": "chunk-001",
                "document_id": "sales-playbook",
                "document_title": "Sales Playbook",
                "version": "1",
                "source_file": "sales_playbook.md",
                "section_path": "Opportunity Management",
                "content": (
                    "Sales representatives should "
                    "review stalled opportunities "
                    "and conduct timely follow-ups."
                ),
            }
        ]

    async def fake_generate_hybrid_answer(**kwargs):

        return {
            "answer": (
                "Bookings declined. The sales playbook "
                "recommends reviewing stalled opportunities [A1] [S1]."
            ),
            "citations": [],
            "source_ids": ["A1", "S1"],
            "insufficient_evidence": False,
            "analytics_tool": "get_bookings_by_month",
            "retrieved_chunk_count": 1,
            "generation": None,
        }

    monkeypatch.setattr(
        graph_module,
        "semantic_search",
        fake_semantic_search,
    )

    monkeypatch.setattr(
        graph_module,
        "generate_hybrid_answer",
        fake_generate_hybrid_answer,
    )

    access_context = create_document_access_context(
        subject_id=101,
        role_names=["revops_analyst"],
    )

    graph = graph_module.build_day38_graph(
        db=object(),
        embedding_service=object(),
        access_context=access_context,
        provider=FakeExtractionProvider(filter_extraction()),
    )

    result = await graph.ainvoke(
        graph_module.create_initial_state(
            question=(
                "Why did bookings decline and "
                "what does the sales playbook recommend?"
            ),
            tool_arguments={
                "start_date": "2026-10-01",
                "end_date": "2026-10-31",
                "region": None,
                "owner_id": None,
            },
        )
    )

    # Intent classification
    assert result["intent"] == "bookings_analytics"
    assert result["requires_knowledge"] is True

    # Analytics execution
    assert result["tool_name"] == "get_bookings_by_month"
    assert result["analytics_result"]["test_result"] is True
    assert len(mock_executor) == 1

    # RAG retrieval
    assert len(result["retrieved_chunks"]) == 1

    # Hybrid answer generation
    assert result["status"] == "completed"

    assert result["rag_result"]["source_ids"] == [
        "A1",
        "S1",
    ]

    # Actual execution trace
    assert result["execution_steps"] == [
        "contextualize_question",
        "normalize_question",
        "classify_intent",
        "extract_analytics_filters",
        "execute_analytics_tool",
        "retrieve_knowledge",
        "generate_hybrid_answer",
        "finalize_response",
    ]
@pytest.mark.asyncio
async def test_knowledge_request_routes_directly_to_rag(
    mock_executor,
    monkeypatch,
):

    import app.agents.graphs.analytics_graph as graph_module

    from app.services.rag.access_control import (
        create_document_access_context,
    )

    async def fake_semantic_search(**kwargs):

        return [
            {
                "chunk_id": "chunk-002",
                "document_id": "pricing-policy",
                "document_title": "Pricing and Discount Policy",
                "version": "1",
                "source_file": "pricing_and_discount_policy.md",
                "section_path": "Discount Approvals",
                "content": (
                    "Discount approvals must follow "
                    "the company's internal approval process."
                ),
            }
        ]

    async def fake_generate_grounded_answer(**kwargs):

        return {
            "answer": (
                "Discount approvals must follow "
                "the company's internal approval process [S1]."
            ),
            "citations": [],
            "source_ids": ["S1"],
            "insufficient_evidence": False,
            "retrieved_chunk_count": 1,
        }

    monkeypatch.setattr(
        graph_module,
        "semantic_search",
        fake_semantic_search,
    )

    monkeypatch.setattr(
        graph_module,
        "generate_grounded_answer",
        fake_generate_grounded_answer,
    )

    access_context = create_document_access_context(
        subject_id=101,
        role_names=["revops_analyst"],
    )

    graph = graph_module.build_day38_graph(
        db=object(),
        embedding_service=object(),
        access_context=access_context,
        provider=object(),
    )

    result = await graph.ainvoke(
        graph_module.create_initial_state(
            question=(
                "What does our discount approval policy say?"
            )
        )
    )

    # Intent classification
    assert result["intent"] == "knowledge_question"
    assert result["requires_knowledge"] is True

    # Analytics must be skipped
    assert result["analytics_result"] is None
    assert len(mock_executor) == 0

    # RAG retrieval
    assert len(result["retrieved_chunks"]) == 1

    # Grounded answer generation
    assert result["status"] == "completed"

    assert result["rag_result"]["source_ids"] == [
        "S1"
    ]

    # Actual execution trace
    assert result["execution_steps"] == [
        "contextualize_question",
        "normalize_question",
        "classify_intent",
        "retrieve_knowledge",
        "generate_grounded_answer",
        "finalize_response",
    ]

@pytest.mark.asyncio
async def test_unsupported_request_does_not_execute_tool(
    mock_executor,
):
    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            "What is the weather tomorrow?"
        )
    )

    assert result["intent"] == "unsupported_request"
    assert result["status"] == "unsupported"
    assert len(mock_executor) == 0


# 👇 ADD THIS NEW TEST FUNCTION HERE 👇
@pytest.mark.asyncio
async def test_sales_target_missing_dates_requests_clarification(
    mock_executor,
):
    graph = analytics_graph.build_day38_graph(
        db=object()
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Which reps are below quota?"
        )
    )

    assert result["intent"] == "sales_target_analytics"
    assert result["status"] == "needs_clarification"
    assert "exact start and end dates" in result["final_answer"]
    assert len(mock_executor) == 0

@pytest.mark.asyncio
async def test_graph_extracts_region_from_natural_language(
    mock_executor,
):
    provider = FakeExtractionProvider(
        filter_extraction(
            region="North",
        )
    )

    graph = analytics_graph.build_day38_graph(
        db=object(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me the North pipeline.",
        )
    )

    assert result["intent"] == "pipeline_analytics"
    assert result["tool_arguments"]["region"] == "North"

    assert len(mock_executor) == 1
    assert mock_executor[0]["arguments"]["region"] == "North"

    assert provider.output_model is AnalyticsFilterExtraction


@pytest.mark.asyncio
async def test_explicit_api_arguments_override_extracted_filters(
    mock_executor,
):
    provider = FakeExtractionProvider(
        filter_extraction(
            region="North",
        )
    )

    graph = analytics_graph.build_day38_graph(
        db=object(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me the North pipeline.",
            tool_arguments={
                "region": "South",
            },
        )
    )

    assert result["tool_arguments"]["region"] == "South"
    assert mock_executor[0]["arguments"]["region"] == "South"


@pytest.mark.asyncio
async def test_graph_extracts_booking_date_range(
    mock_executor,
):
    provider = FakeExtractionProvider(
        filter_extraction(
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
        )
    )

    graph = analytics_graph.build_day38_graph(
        db=object(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="What did we book last month?",
        )
    )

    assert result["intent"] == "bookings_analytics"

    assert result["tool_arguments"]["start_date"] == (
        "2026-11-01"
    )

    assert result["tool_arguments"]["end_date"] == (
        "2026-11-30"
    )

    assert "reference_date" in provider.prompt
    assert len(mock_executor) == 1


@pytest.mark.asyncio
async def test_graph_extracts_account_status(
    mock_executor,
):
    provider = FakeExtractionProvider(
        filter_extraction(
            account_status="customer",
        )
    )

    graph = analytics_graph.build_day38_graph(
        db=object(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me our customer accounts.",
        )
    )

    assert result["intent"] == "account_analytics"
    assert result["tool_arguments"]["account_status"] == "customer"

    assert mock_executor[0]["arguments"]["account_status"] == (
        "customer"
    )


@pytest.mark.asyncio
async def test_quota_question_without_period_requests_clarification(
    mock_executor,
):
    provider = FakeExtractionProvider(
        filter_extraction()
    )

    graph = analytics_graph.build_day38_graph(
        db=object(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Which reps are below quota?",
        )
    )

    assert result["intent"] == "sales_target_analytics"
    assert result["status"] == "needs_clarification"

    assert "exact sales target reporting period" in (
        result["final_answer"]
    )

    assert len(mock_executor) == 0


@pytest.mark.asyncio
async def test_graph_resolves_salesperson_name_to_database_id(
    mock_executor,
):
    class FakeDatabase:

        def execute(self, statement):
            return SimpleNamespace(
                all=lambda: [(42,)]
            )

    provider = FakeExtractionProvider(
        filter_extraction(
            salesperson="Alex Morgan",
        )
    )

    graph = analytics_graph.build_day38_graph(
        db=FakeDatabase(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show Alex Morgan's sales win rate.",
        )
    )

    assert result["tool_arguments"]["owner_id"] == 42

    assert mock_executor[0]["arguments"]["owner_id"] == 42

@pytest.mark.asyncio
async def test_graph_resolves_product_name_to_database_id(
    mock_executor,
):
    class FakeDatabase:

        def execute(self, statement):
            return SimpleNamespace(
                all=lambda: [(7,)]
            )

    provider = FakeExtractionProvider(
        filter_extraction(
            product="Enterprise Analytics",
        )
    )

    graph = analytics_graph.build_day38_graph(
        db=FakeDatabase(),
        provider=provider,
    )

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question=(
                "Show me the win rate for Enterprise Analytics."
            ),
        )
    )

    assert result["intent"] == "sales_performance"
    assert result["tool_arguments"]["product_ids"] == [7]

    assert mock_executor[0]["arguments"]["product_ids"] == [7]