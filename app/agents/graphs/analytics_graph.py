import logging
import operator

from typing import Annotated, Any, TypedDict

from sqlalchemy.orm import Session
from langgraph.graph import END, START, StateGraph

from app.agents.intent_classifier import classify_user_intent
from app.services.llm.tool_executor import execute_revops_tool


logger = logging.getLogger(__name__)


INTENT_TO_TOOL = {
    "pipeline_analytics": "get_pipeline_overview",
    "bookings_analytics": "get_bookings_by_month",
    "account_analytics": "get_account_summaries",
    "sales_performance": "get_win_rate_by_owner",
    "sales_target_analytics": "get_salesperson_performance",
}


DEFAULT_TOOL_ARGUMENTS = {
    "pipeline_analytics": {
        "region": None,
    },
    "bookings_analytics": {
        "start_date": None,
        "end_date": None,
        "region": None,
        "owner_id": None,
    },
    "account_analytics": {
        "region": None,
        "owner_id": None,
        "account_status": None,
    },
    "sales_performance": {
        "start_date": None,
        "end_date": None,
        "region": None,
        "owner_id": None,
        "product_ids": [],
    },
}


class NexusFlowAnalyticsState(TypedDict):

    question: str
    normalized_question: str

    intent: str
    classification_reason: str

    tool_name: str
    tool_arguments: dict[str, Any]

    route: str
    status: str
    response_message: str

    analytics_result: Any
    error_message: str

    execution_steps: Annotated[list[str], operator.add]


def normalize_question(state: NexusFlowAnalyticsState) -> dict:

    normalized = " ".join(state["question"].split())

    if not normalized:
        raise ValueError("Question cannot be empty.")

    return {
        "normalized_question": normalized,
        "execution_steps": ["normalize_question"],
    }


def classify_intent_node(state: NexusFlowAnalyticsState) -> dict:

    classification = classify_user_intent(
        state["normalized_question"]
    )

    return {
        "intent": classification.intent,
        "classification_reason": classification.reason,
        "execution_steps": ["classify_intent"],
    }


def route_after_classification(state: NexusFlowAnalyticsState):

    intent = state["intent"]

    if intent in INTENT_TO_TOOL:
        return "analytics_execution"

    non_analytics_routes = {
        "knowledge_question": "knowledge_route",
        "general_conversation": "general_route",
        "unsupported_request": "unsupported_route",
        "direct_sql_request": "direct_sql_route",
        "destructive_request": "destructive_route",
        "clarification_required": "clarification_route",
    }

    return non_analytics_routes.get(
        intent,
        "clarification_route",
    )


def create_analytics_execution_node(db: Session):

    def execute_analytics_node(
        state: NexusFlowAnalyticsState,
    ) -> dict:

        intent = state["intent"]

        tool_name = INTENT_TO_TOOL[intent]

        # Start with defaults for optional arguments.
        # Explicitly supplied arguments override defaults.
        arguments = {
            **DEFAULT_TOOL_ARGUMENTS.get(intent, {}),
            **state["tool_arguments"],
        }

        try:
            result = execute_revops_tool(
                db=db,
                tool_name=tool_name,
                arguments=arguments,
            )

            return {
                "tool_name": tool_name,
                "tool_arguments": arguments,
                "route": tool_name,
                "status": "completed",
                "analytics_result": result,
                "error_message": "",
                "response_message": (
                    f"Analytics completed using {tool_name}."
                ),
                "execution_steps": [
                    "execute_analytics_tool"
                ],
            }

        except Exception:
            logger.exception(
                "Analytics execution failed. Tool: %s",
                tool_name,
            )

            return {
                "tool_name": tool_name,
                "tool_arguments": arguments,
                "route": tool_name,
                "status": "tool_execution_failed",
                "analytics_result": None,
                "error_message": (
                    "The requested analytics operation could not "
                    "be completed."
                ),
                "response_message": (
                    "Analytics execution failed."
                ),
                "execution_steps": [
                    "execute_analytics_tool_failed"
                ],
            }

    return execute_analytics_node


def create_route_node(
    route: str,
    status: str,
    message: str,
    node_name: str,
):

    def route_node(state: NexusFlowAnalyticsState) -> dict:

        return {
            "route": route,
            "status": status,
            "response_message": message,
            "execution_steps": [node_name],
        }

    return route_node


def build_day38_graph(db: Session):

    builder = StateGraph(NexusFlowAnalyticsState)

    # Core processing nodes.
    builder.add_node(
        "normalize_question",
        normalize_question,
    )

    builder.add_node(
        "classify_intent",
        classify_intent_node,
    )

    # Real analytics execution node.
    builder.add_node(
        "analytics_execution",
        create_analytics_execution_node(db),
    )

    # Non-analytics destination nodes.
    route_nodes = {
        "knowledge_route": (
            "knowledge_question",
            "ready_for_rag",
            "Knowledge route selected. RAG execution is planned for Day 39.",
        ),
        "general_route": (
            "general_conversation",
            "handled",
            "General conversational request.",
        ),
        "unsupported_route": (
            "unsupported_request",
            "unsupported",
            "Request is outside the supported RevOps scope.",
        ),
        "direct_sql_route": (
            "direct_sql_request",
            "blocked",
            "Direct SQL requests are not permitted.",
        ),
        "destructive_route": (
            "destructive_request",
            "blocked",
            "Destructive requests are blocked. No data was modified.",
        ),
        "clarification_route": (
            "clarification_required",
            "needs_clarification",
            "More information is required.",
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

    # Initial transitions.
    builder.add_edge(
        START,
        "normalize_question",
    )

    builder.add_edge(
        "normalize_question",
        "classify_intent",
    )

    # Conditional routing.
    builder.add_conditional_edges(
        "classify_intent",
        route_after_classification,
    )

    # Analytics branch.
    builder.add_edge(
        "analytics_execution",
        END,
    )

    # Non-analytics branches.
    for node_name in route_nodes:
        builder.add_edge(node_name, END)

    return builder.compile()


def create_initial_state(
    question: str,
    tool_arguments: dict | None = None,
) -> NexusFlowAnalyticsState:

    return {
        "question": question,
        "normalized_question": "",
        "intent": "",
        "classification_reason": "",

        "tool_name": "",
        "tool_arguments": tool_arguments or {},

        "route": "",
        "status": "",
        "response_message": "",

        "analytics_result": None,
        "error_message": "",

        "execution_steps": [],
    }