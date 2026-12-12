import operator
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.intent_classifier import classify_user_intent


class NexusFlowIntentState(TypedDict):
    question: str
    normalized_question: str

    intent: str
    classification_reason: str

    route: str
    status: str
    response_message: str

    execution_steps: Annotated[list[str], operator.add]


def normalize_question(state: NexusFlowIntentState) -> dict:
    """Normalize whitespace without changing the original question."""

    normalized = " ".join(state["question"].split())

    if not normalized:
        raise ValueError("Question cannot be empty.")

    return {
        "normalized_question": normalized,
        "execution_steps": ["normalize_question"],
    }


def classify_intent_node(state: NexusFlowIntentState) -> dict:
    """Classify the normalized question."""

    classification = classify_user_intent(
        state["normalized_question"]
    )

    return {
        "intent": classification.intent,
        "classification_reason": classification.reason,
        "execution_steps": ["classify_intent"],
    }


def create_route_node(
    route: str,
    status: str,
    message: str,
    node_name: str,
):
    """
    Create a route node.

    These nodes only mark the selected destination.
    They do not execute analytics or RAG operations.
    """

    def route_node(state: NexusFlowIntentState) -> dict:
        return {
            "route": route,
            "status": status,
            "response_message": message,
            "execution_steps": [node_name],
        }

    return route_node


def route_after_classification(
    state: NexusFlowIntentState,
) -> Literal[
    "pipeline_route",
    "bookings_route",
    "sales_performance_route",
    "sales_target_route",
    "account_route",
    "knowledge_route",
    "general_route",
    "unsupported_route",
    "direct_sql_route",
    "destructive_route",
    "clarification_route",
]:

    route_mapping = {
        "pipeline_analytics": "pipeline_route",
        "bookings_analytics": "bookings_route",
        "sales_performance": "sales_performance_route",
        "sales_target_analytics": "sales_target_route",
        "account_analytics": "account_route",
        "knowledge_question": "knowledge_route",
        "general_conversation": "general_route",
        "unsupported_request": "unsupported_route",
        "direct_sql_request": "direct_sql_route",
        "destructive_request": "destructive_route",
        "clarification_required": "clarification_route",
    }

    return route_mapping.get(
        state["intent"],
        "clarification_route",
    )


def build_day37_graph():
    builder = StateGraph(NexusFlowIntentState)

    # Register processing nodes.
    builder.add_node("normalize_question", normalize_question)
    builder.add_node("classify_intent", classify_intent_node)

    # Register destination nodes.
    route_nodes = {
        "pipeline_route": (
            "pipeline_analytics",
            "ready_for_analytics",
            "Pipeline request classified. Analytics execution will be added in Day 38.",
        ),
        "bookings_route": (
            "bookings_analytics",
            "ready_for_analytics",
            "Bookings request classified. Analytics execution will be added in Day 38.",
        ),
        "sales_performance_route": (
            "sales_performance",
            "ready_for_analytics",
            "Sales performance request classified. Analytics execution will be added in Day 38.",
        ),
        "sales_target_route": (
            "sales_target_analytics",
            "ready_for_analytics",
            "Sales target request classified. Analytics execution will be added in Day 38.",
        ),
        "account_route": (
            "account_analytics",
            "ready_for_analytics",
            "Account request classified. Analytics execution will be added in Day 38.",
        ),
        "knowledge_route": (
            "knowledge_question",
            "ready_for_rag",
            "Knowledge request classified. RAG execution will be added in Day 39.",
        ),
        "general_route": (
            "general_conversation",
            "handled",
            "This looks like a general conversational message.",
        ),
        "unsupported_route": (
            "unsupported_request",
            "unsupported",
            "This request is outside the supported NexusFlow RevOps scope.",
        ),
        "direct_sql_route": (
            "direct_sql_request",
            "blocked",
            "Direct SQL access is not permitted through the agent.",
        ),
        "destructive_route": (
            "destructive_request",
            "blocked",
            "This request could modify or delete business data. No data changes were made.",
        ),
        "clarification_route": (
            "clarification_required",
            "needs_clarification",
            "The request is unclear. More information is required.",
        ),
    }

    for node_name, (route, status, message) in route_nodes.items():
        builder.add_node(
            node_name,
            create_route_node(
                route=route,
                status=status,
                message=message,
                node_name=node_name,
            ),
        )

    # Fixed transitions before classification.
    builder.add_edge(START, "normalize_question")
    builder.add_edge("normalize_question", "classify_intent")

    # Dynamic transition after classification.
    builder.add_conditional_edges(
        "classify_intent",
        route_after_classification,
    )

    # Every destination node terminates this graph.
    for node_name in route_nodes:
        builder.add_edge(node_name, END)

    return builder.compile()


def create_initial_state(question: str) -> NexusFlowIntentState:
    return {
        "question": question,
        "normalized_question": "",
        "intent": "",
        "classification_reason": "",
        "route": "",
        "status": "",
        "response_message": "",
        "execution_steps": [],
    }