import pytest

from types import SimpleNamespace

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
)

from app.agents.graphs.analytics_graph import (
    create_contextualize_question_node,
    create_initial_state,
    finalize_response_node,
)

from app.schemas.llm import ContextualizedQuestion


@pytest.mark.asyncio
async def test_first_question_does_not_need_contextualization():

    node = create_contextualize_question_node(
        provider=None
    )

    state = create_initial_state(
        question="Show October bookings."
    )

    result = await node(state)

    assert result["contextualized_question"] == (
        "Show October bookings."
    )

    assert result["is_follow_up"] is False

    assert result["tool_arguments"] == {}

@pytest.mark.asyncio
async def test_follow_up_question_uses_conversation_history():

    captured = {}

    class FakeProvider:

        async def generate_structured(
            self,
            prompt,
            output_model,
            instructions,
        ):

            captured["prompt"] = prompt
            captured["output_model"] = output_model
            captured["instructions"] = instructions

            return SimpleNamespace(
                data=ContextualizedQuestion(
                    standalone_question=(
                        "Which region contributed the most "
                        "to October 2026 bookings?"
                    ),
                    is_follow_up=True,
                )
            )

    state = create_initial_state(
        question="Which region contributed the most?"
    )

    state["messages"] = [
        HumanMessage(
            content="Show bookings for October 2026."
        ),
        AIMessage(
            content="October bookings totalled ₹85 lakh."
        ),
        HumanMessage(
            content="Which region contributed the most?"
        ),
    ]

    state["tool_arguments"] = {
        "start_date": "2026-10-01",
        "end_date": "2026-10-31",
        "region": None,
        "owner_id": None,
    }

    node = create_contextualize_question_node(
        provider=FakeProvider()
    )

    result = await node(state)

    assert result["is_follow_up"] is True

    assert result["contextualized_question"] == (
        "Which region contributed the most "
        "to October 2026 bookings?"
    )

    # Previous reporting period is preserved.
    assert result["tool_arguments"]["start_date"] == (
        "2026-10-01"
    )

    assert result["tool_arguments"]["end_date"] == (
        "2026-10-31"
    )

    assert captured["output_model"] is ContextualizedQuestion

    assert "October 2026" in captured["prompt"]

@pytest.mark.asyncio
async def test_independent_question_does_not_reuse_old_filters():

    class FakeProvider:

        async def generate_structured(
            self,
            prompt,
            output_model,
            instructions,
        ):

            return SimpleNamespace(
                data=ContextualizedQuestion(
                    standalone_question=(
                        "Show our current sales pipeline."
                    ),
                    is_follow_up=False,
                )
            )

    state = create_initial_state(
        question="Show our current sales pipeline."
    )

    state["messages"] = [
        HumanMessage(
            content="Show October bookings."
        ),
        AIMessage(
            content="October bookings totalled ₹85 lakh."
        ),
        HumanMessage(
            content="Show our current sales pipeline."
        ),
    ]

    # Previous booking filters must not carry forward.
    state["tool_arguments"] = {
        "start_date": "2026-10-01",
        "end_date": "2026-10-31",
    }

    node = create_contextualize_question_node(
        provider=FakeProvider()
    )

    result = await node(state)

    assert result["is_follow_up"] is False

    assert result["tool_arguments"] == {}

def test_finalize_response_appends_ai_message():

    state = create_initial_state(
        question="Show our sales pipeline."
    )

    state["response_message"] = (
        "Analytics completed using get_pipeline_overview."
    )

    result = finalize_response_node(state)

    assert result["final_answer"] == (
        "Analytics completed using get_pipeline_overview."
    )

    assert len(result["messages"]) == 1

    assert isinstance(result["messages"][0], AIMessage)

    assert result["messages"][0].content == (
        result["final_answer"]
    )