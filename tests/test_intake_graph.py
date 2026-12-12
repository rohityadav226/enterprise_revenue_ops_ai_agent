import pytest

from app.agents.graphs.intake_graph import (
    build_intake_graph,
    create_initial_state,
)


@pytest.fixture
def graph():

    return build_intake_graph()


def test_graph_executes_all_nodes(graph):

    initial_state = create_initial_state(
        question="Show me North pipeline."
    )

    result = graph.invoke(
        initial_state
    )

    assert result["execution_steps"] == [
        "normalize_question",
        "inspect_question",
        "prepare_result",
    ]


def test_question_is_normalized(graph):

    initial_state = create_initial_state(
        question="   Show    me   North pipeline.   "
    )

    result = graph.invoke(
        initial_state
    )

    assert result["normalized_question"] == (
        "Show me North pipeline."
    )


def test_question_metadata_is_calculated(graph):

    initial_state = create_initial_state(
        question="Show me North pipeline."
    )

    result = graph.invoke(
        initial_state
    )

    assert result["word_count"] == 4

    assert result["character_count"] == len("Show me North pipeline.")


def test_graph_returns_ready_status(graph):

    initial_state = create_initial_state(
        question="Show me bookings."
    )

    result = graph.invoke(
        initial_state
    )

    assert result["status"] == "ready_for_routing"

    assert result["intake_summary"]


def test_original_question_is_preserved(graph):

    original_question = (
        "   Show    me   North pipeline.   "
    )

    result = graph.invoke(
        create_initial_state(original_question)
    )

    assert result["question"] == original_question

    assert result["normalized_question"] == (
        "Show me North pipeline."
    )


def test_empty_question_is_rejected(graph):

    initial_state = create_initial_state(
        question="     "
    )

    with pytest.raises(
        ValueError,
        match="Question cannot be empty",
    ):

        graph.invoke(initial_state)