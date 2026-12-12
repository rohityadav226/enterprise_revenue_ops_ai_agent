from operator import add
from typing import Annotated

from typing_extensions import TypedDict

from langgraph.graph import (
    START,
    END,
    StateGraph,
)


class NexusFlowIntakeState(TypedDict):

    question: str

    normalized_question: str

    word_count: int

    character_count: int

    status: str

    intake_summary: str

    execution_steps: Annotated[
        list[str],
        add
    ]

def normalize_question(
    state: NexusFlowIntakeState,
) -> dict:

    question = state["question"]

    # Normalize whitespace.
    normalized_question = " ".join(
        question.split()
    )

    if not normalized_question:

        raise ValueError(
            "Question cannot be empty."
        )

    return {
        "normalized_question": normalized_question,

        "execution_steps": [
            "normalize_question"
        ],
    }

def inspect_question(
    state: NexusFlowIntakeState,
) -> dict:

    question = state["normalized_question"]

    word_count = len(
        question.split()
    )

    character_count = len(
        question
    )

    return {
        "word_count": word_count,

        "character_count": character_count,

        "execution_steps": [
            "inspect_question"
        ],
    }

def prepare_result(
    state: NexusFlowIntakeState,
) -> dict:

    summary = (
        f"Received a question containing "
        f"{state['word_count']} words "
        f"and {state['character_count']} characters."
    )

    return {
        "status": "ready_for_routing",

        "intake_summary": summary,

        "execution_steps": [
            "prepare_result"
        ],
    }

def build_intake_graph():

    # 1. Create the graph using our state schema.
    builder = StateGraph(
        NexusFlowIntakeState
    )

    # 2. Register the nodes.
    builder.add_node(
        "normalize_question",
        normalize_question,
    )

    builder.add_node(
        "inspect_question",
        inspect_question,
    )

    builder.add_node(
        "prepare_result",
        prepare_result,
    )

    # 3. Define the execution sequence.
    builder.add_edge(
        START,
        "normalize_question",
    )

    builder.add_edge(
        "normalize_question",
        "inspect_question",
    )

    builder.add_edge(
        "inspect_question",
        "prepare_result",
    )

    builder.add_edge(
        "prepare_result",
        END,
    )

    # 4. Compile the graph.
    return builder.compile()

def create_initial_state(
    question: str,
) -> NexusFlowIntakeState:

    return {
        "question": question,
        "normalized_question": "",
        "word_count": 0,
        "character_count": 0,
        "status": "received",
        "intake_summary": "",
        "execution_steps": [],
    }