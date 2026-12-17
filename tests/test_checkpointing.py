import pytest

from langgraph.checkpoint.memory import InMemorySaver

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

@pytest.mark.asyncio
async def test_graph_saves_checkpoint_for_thread(
    mock_executor,
):

    checkpointer = InMemorySaver()

    graph = analytics_graph.build_day38_graph(
        db=object(),
        checkpointer=checkpointer,
    )

    config = {
        "configurable": {
            "thread_id": "test-thread-001",
        }
    }

    result = await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me the North pipeline.",
            tool_arguments={
                "region": "North",
            },
        ),
        config=config,
    )

    assert result["status"] == "completed"

    # Retrieve saved graph state.
    snapshot = await graph.aget_state(config)

    assert snapshot.values["intent"] == (
        "pipeline_analytics"
    )

    assert snapshot.values["tool_name"] == (
        "get_pipeline_overview"
    )

    assert snapshot.values["question"] == (
        "Show me the North pipeline."
    )

    assert snapshot.config["configurable"]["thread_id"] == (
        "test-thread-001"
    )

@pytest.mark.asyncio
async def test_checkpoint_state_is_isolated_between_threads(
    mock_executor,
):

    checkpointer = InMemorySaver()

    graph = analytics_graph.build_day38_graph(
        db=object(),
        checkpointer=checkpointer,
    )

    config_1 = {
        "configurable": {
            "thread_id": "conversation-001",
        }
    }

    config_2 = {
        "configurable": {
            "thread_id": "conversation-002",
        }
    }

    await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me the North pipeline.",
            tool_arguments={"region": "North"},
        ),
        config=config_1,
    )

    await graph.ainvoke(
        analytics_graph.create_initial_state(
            question="Show me the South pipeline.",
            tool_arguments={"region": "South"},
        ),
        config=config_2,
    )

    state_1 = await graph.aget_state(config_1)

    state_2 = await graph.aget_state(config_2)

    assert state_1.values["question"] == (
        "Show me the North pipeline."
    )

    assert state_2.values["question"] == (
        "Show me the South pipeline."
    )

    assert state_1.values["tool_arguments"]["region"] == (
        "North"
    )

    assert state_2.values["tool_arguments"]["region"] == (
        "South"
    )