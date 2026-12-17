import json
import os

from uuid import uuid4
from types import SimpleNamespace

import pytest

from sqlalchemy.engine import make_url

from langgraph.checkpoint.postgres.aio import (
    AsyncPostgresSaver,
)

from app.agents.graphs import analytics_graph

from app.schemas.llm import (
    ContextualizedQuestion,
    AnalyticsFilterExtraction,
)

class FakeContextualizationProvider:

    async def generate_structured(
        self,
        prompt,
        output_model,
        instructions,
    ):
        payload = json.loads(prompt)

        # 1. Conversation contextualization
        if output_model is ContextualizedQuestion:

            latest_question = payload["latest_user_question"]

            history = payload.get("conversation_history", [])

            history_text = " ".join(
                message["content"]
                for message in history
            ).lower()

            if (
                "break that pipeline down by stage"
                in latest_question.lower()
                and "north pipeline" in history_text
            ):
                return SimpleNamespace(
                    data=ContextualizedQuestion(
                        standalone_question=(
                            "Break down the North pipeline by stage."
                        ),
                        is_follow_up=True,
                    )
                )

            return SimpleNamespace(
                data=ContextualizedQuestion(
                    standalone_question=latest_question,
                    is_follow_up=False,
                )
            )

        # 2. Analytics filter extraction
        if output_model is AnalyticsFilterExtraction:

            return SimpleNamespace(
                data=AnalyticsFilterExtraction(
                    region=None,
                    start_date=None,
                    end_date=None,
                    period_start=None,
                    period_end=None,
                    account_status=None,
                    salesperson=None,
                    product=None,
                )
            )

        raise AssertionError(
            f"Unexpected structured output model: {output_model}"
        )

@pytest.mark.asyncio
async def test_postgres_checkpoint_survives_reconnection(
    monkeypatch,
):

    database_url = os.getenv("TEST_DATABASE_URL")

    assert database_url, (
        "TEST_DATABASE_URL must be configured."
    )

    url = make_url(database_url)

    assert url.get_backend_name() == "postgresql"

    assert url.database.endswith("_test")

    checkpoint_dsn = (
        url.set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )

    tool_calls = []

    def fake_execute_revops_tool(
        db,
        tool_name,
        arguments,
    ):

        tool_calls.append({
            "tool_name": tool_name,
            "arguments": arguments,
        })

        return {
            "tool": tool_name,
            "region": arguments.get("region"),
            "stage_breakdown": {
                "qualification": 10,
                "proposal": 5,
            },
        }

    monkeypatch.setattr(
        analytics_graph,
        "execute_revops_tool",
        fake_execute_revops_tool,
    )

    thread_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    # First connection: create conversation.
    async with AsyncPostgresSaver.from_conn_string(
        checkpoint_dsn
    ) as checkpointer:

        await checkpointer.setup()

        graph = analytics_graph.build_day38_graph(
            db=object(),
            provider=FakeContextualizationProvider(),
            checkpointer=checkpointer,
        )

        first_result = await graph.ainvoke(
            analytics_graph.create_initial_state(
                question="Show me the North pipeline.",
                tool_arguments={
                    "region": "North",
                },
            ),
            config=config,
        )

        assert first_result["status"] == "completed"

        assert first_result["tool_arguments"]["region"] == (
            "North"
        )

        first_snapshot = await graph.aget_state(config)

        assert len(first_snapshot.values["messages"]) == 2

        assert first_snapshot.values["messages"][-1].type == "ai"

    # First connection has now closed.

    # Second connection: restore conversation.
    async with AsyncPostgresSaver.from_conn_string(
        checkpoint_dsn
    ) as checkpointer:

        await checkpointer.setup()

        graph = analytics_graph.build_day38_graph(
            db=object(),
            provider=FakeContextualizationProvider(),
            checkpointer=checkpointer,
        )

        restored_snapshot = await graph.aget_state(config)

        assert restored_snapshot is not None

        assert restored_snapshot.values["question"] == (
            "Show me the North pipeline."
        )

        assert len(restored_snapshot.values["messages"]) == 2

        assert restored_snapshot.values["tool_arguments"]["region"] == (
            "North"
        )

        # Continue the existing conversation.
        second_result = await graph.ainvoke(
            analytics_graph.create_initial_state(
                question="Break that pipeline down by stage."
            ),
            config=config,
        )

        assert second_result["is_follow_up"] is True

        assert second_result["normalized_question"] == (
            "Break down the North pipeline by stage."
        )

        assert second_result["tool_arguments"]["region"] == (
            "North"
        )

        assert len(tool_calls) == 2

        assert tool_calls[1]["arguments"]["region"] == (
            "North"
        )

        final_snapshot = await graph.aget_state(config)

        messages = final_snapshot.values["messages"]

        assert len(messages) == 4

        assert messages[0].type == "human"
        assert messages[1].type == "ai"
        assert messages[2].type == "human"
        assert messages[3].type == "ai"


@pytest.mark.asyncio
async def test_postgres_threads_remain_isolated(
    monkeypatch,
):

    database_url = os.getenv("TEST_DATABASE_URL")

    assert database_url, (
        "TEST_DATABASE_URL must be configured."
    )

    url = make_url(database_url)

    assert url.database.endswith("_test")

    checkpoint_dsn = (
        url.set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )

    def fake_execute_revops_tool(
        db,
        tool_name,
        arguments,
    ):

        return {
            "tool": tool_name,
            "region": arguments.get("region"),
        }

    monkeypatch.setattr(
        analytics_graph,
        "execute_revops_tool",
        fake_execute_revops_tool,
    )

    north_thread = str(uuid4())
    south_thread = str(uuid4())

    north_config = {
        "configurable": {
            "thread_id": north_thread,
        }
    }

    south_config = {
        "configurable": {
            "thread_id": south_thread,
        }
    }

    async with AsyncPostgresSaver.from_conn_string(
        checkpoint_dsn
    ) as checkpointer:

        await checkpointer.setup()

        graph = analytics_graph.build_day38_graph(
            db=object(),
            provider=None,
            checkpointer=checkpointer,
        )

        await graph.ainvoke(
            analytics_graph.create_initial_state(
                question="Show me the North pipeline.",
                tool_arguments={"region": "North"},
            ),
            config=north_config,
        )

        await graph.ainvoke(
            analytics_graph.create_initial_state(
                question="Show me the South pipeline.",
                tool_arguments={"region": "South"},
            ),
            config=south_config,
        )

        north_state = await graph.aget_state(north_config)

        south_state = await graph.aget_state(south_config)

        assert north_state.values["question"] == (
            "Show me the North pipeline."
        )

        assert south_state.values["question"] == (
            "Show me the South pipeline."
        )

        assert north_state.values["tool_arguments"]["region"] == (
            "North"
        )

        assert south_state.values["tool_arguments"]["region"] == (
            "South"
        )

        assert (
            north_state.config["configurable"]["thread_id"]
            != south_state.config["configurable"]["thread_id"]
        )

        assert len(north_state.values["messages"]) == 2

        assert len(south_state.values["messages"]) == 2