import logging
import operator
import re
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, TypedDict

from sqlalchemy.orm import Session
from langgraph.graph import END, START, StateGraph

from app.agents.intent_classifier import classify_user_intent
from app.services.llm.tool_executor import execute_revops_tool

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.retrieval_service import (
    semantic_search,
)

from app.services.rag.access_control import (
    DocumentAccessContext,
)

from app.services.rag.rag_answer_service import (
    generate_grounded_answer,
    generate_hybrid_answer,
)

from langchain_core.messages import (
    AnyMessage,
    HumanMessage,
    AIMessage,
)

from langgraph.graph.message import add_messages
import json

from app.prompts.conversation_prompts import (
    CONVERSATION_CONTEXT_INSTRUCTIONS,
)

from app.agents.analytics_answer_builder import (
    build_analytics_answer,
    build_pipeline_stage_answer,
)
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select, func, or_

from app.models import (
    UserModel,
    ProductModel,
)

from app.schemas.llm import (
    ContextualizedQuestion,
    AnalyticsFilterExtraction,
)

from app.prompts.analytics_filter_prompts import (
    ANALYTICS_FILTER_EXTRACTION_INSTRUCTIONS,
)

logger = logging.getLogger(__name__)


INTENT_TO_TOOL = {
    "pipeline_analytics": "get_pipeline_overview",
    "pipeline_stage_analytics": "get_pipeline_stage_distribution",
    "bookings_analytics": "get_bookings_by_month",
    "account_analytics": "get_account_summaries",
    "sales_performance": "get_win_rate_by_owner",
    "sales_target_analytics": "get_salesperson_performance",
}


DEFAULT_TOOL_ARGUMENTS = {
    "pipeline_analytics": {
        "region": None,
    },
    "pipeline_stage_analytics": {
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
    "sales_target_analytics": {
        "region": None,
        "owner_id": None,
    },
}


class NexusFlowAnalyticsState(TypedDict):

    # User input
    question: str
    normalized_question: str

    # Intent classification
    intent: str
    classification_reason: str
    requires_knowledge: bool

    # Analytics tool execution
    tool_name: str
    tool_arguments: dict[str, Any]
    analytics_result: Any

    # RAG execution
    retrieved_chunks: list[dict[str, Any]]
    rag_result: dict[str, Any] | None

    # Workflow routing
    route: str
    status: str
    response_message: str

    # User message
    messages: Annotated[
        list[AnyMessage],
        add_messages,
    ]
    # Contextualized conversation question
    contextualized_question: str
    is_follow_up: bool

    # Arguments supplied for the current request
    request_tool_arguments: dict[str, Any]

    # Final response
    final_answer: str
    # Execution diagnostics
    error_message: str
    execution_steps: list[str]

def format_analytics_number(value: Any) -> str:
    """Format numeric analytics values without unnecessary decimals."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return str(value)

    return f"{number:,.2f}".rstrip("0").rstrip(".")


def get_decimal_value(value: Any) -> Decimal:
    """Convert an analytics value to Decimal for reliable comparisons."""

    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def format_stage_name(stage: str) -> str:
    return stage.replace("_", " ").title()

def build_pipeline_stage_answer(
    question: str,
    analytics_result: list[dict[str, Any]],
) -> str:

    if not analytics_result:
        return "No open pipeline opportunities were found for the requested filters."

    # Determine which metric the user wants to compare.
    if re.search(r"\bweighted\b", question, re.IGNORECASE):
        metric = "weighted_pipeline"
        metric_label = "weighted pipeline"
    else:
        metric = "pipeline_value"
        metric_label = "pipeline value"

    # Check whether the user is asking for a ranking or comparison.
    is_comparison = bool(
        re.search(
            r"\b(which|highest|largest|greatest|most|top|maximum|max)\b",
            question,
            re.IGNORECASE,
        )
    )

    # Comparative answer.
    if is_comparison:

        ranked_stages = sorted(
            analytics_result,
            key=lambda row: get_decimal_value(row.get(metric)),
            reverse=True,
        )

        highest_value = get_decimal_value(
            ranked_stages[0].get(metric)
        )

        highest_stages = [
            row
            for row in ranked_stages
            if get_decimal_value(row.get(metric)) == highest_value
        ]

        if len(highest_stages) > 1:
            stage_names = ", ".join(
                format_stage_name(row["stage"])
                for row in highest_stages
            )

            return (
                f"{stage_names} are tied for the highest "
                f"{metric_label}, at "
                f"{format_analytics_number(highest_value)}."
            )

        highest_stage = ranked_stages[0]
        highest_name = format_stage_name(highest_stage["stage"])

        answer = (
            f"{highest_name} has the highest {metric_label}, "
            f"at {format_analytics_number(highest_value)}."
        )

        if len(ranked_stages) > 1:
            second_stage = ranked_stages[1]
            second_value = get_decimal_value(
                second_stage.get(metric)
            )

            difference = highest_value - second_value

            second_name = format_stage_name(
                second_stage["stage"]
            )

            answer += (
                f" This is "
                f"{format_analytics_number(difference)} higher "
                f"than {second_name} "
                f"({format_analytics_number(second_value)})."
            )

        return answer

    # General stage breakdown answer.
    stage_summaries = []

    for row in analytics_result:

        stage_name = format_stage_name(row["stage"])

        opportunity_count = row.get("opportunity_count", 0)

        opportunity_label = (
            "opportunity"
            if opportunity_count == 1
            else "opportunities"
        )

        pipeline_value = format_analytics_number(
            row.get("pipeline_value", 0)
        )

        weighted_pipeline = format_analytics_number(
            row.get("weighted_pipeline", 0)
        )

        pipeline_percentage = format_analytics_number(
            row.get("pipeline_value_pct", 0)
        )

        stage_summaries.append(
            f"{stage_name}: {opportunity_count} "
            f"{opportunity_label}, "
            f"pipeline value {pipeline_value}, "
            f"weighted pipeline {weighted_pipeline}, "
            f"{pipeline_percentage}% of total pipeline value"
        )

    return "Pipeline breakdown by stage: " + "; ".join(
        stage_summaries
    ) + "."

def append_execution_step(
    state: NexusFlowAnalyticsState,
    step: str,
) -> list[str]:

    return [
        *state.get("execution_steps", []),
        step,
    ]

def create_contextualize_question_node(provider):

    async def contextualize_question_node(
        state: NexusFlowAnalyticsState,
    ) -> dict:

        question = state["question"]

        messages = state.get("messages", [])

        # The last message is the current user question.
        previous_messages = messages[:-1]

        # Only use actual user and assistant messages.
        history = []

        for message in previous_messages:

            if message.type == "human":
                role = "user"

            elif message.type == "ai":
                role = "assistant"

            else:
                continue

            content = message.content

            if not isinstance(content, str):
                content = json.dumps(
                    content,
                    ensure_ascii=False,
                    default=str,
                )

            history.append({
                "role": role,
                "content": content,
            })

        # Limit the context supplied to the LLM.
        history = history[-8:]

        request_arguments = state.get(
            "request_tool_arguments",
            {},
        )

        previous_arguments = state.get(
            "tool_arguments",
            {},
        )

        # First message: no contextualization required.
        if not history:

            return {
                "contextualized_question": question,
                "is_follow_up": False,
                "tool_arguments": request_arguments,
                "execution_steps": append_execution_step(
                    state,
                    "contextualize_question",
                ),
            }

        if provider is None:
            raise RuntimeError(
                "LLM provider is required to contextualize "
                "follow-up questions."
            )

        # Keep conversation history separate from
        # system instructions.
        prompt_payload = {
            "conversation_history": history,
            "latest_user_question": question,
        }

        response = await provider.generate_structured(
            prompt=json.dumps(
                prompt_payload,
                ensure_ascii=False,
            ),
            output_model=ContextualizedQuestion,
            instructions=CONVERSATION_CONTEXT_INSTRUCTIONS,
        )

        resolved = response.data

        contextualized_question = (
            resolved.standalone_question.strip()
        )

        # Preserve previous analytics filters only
        # when the model identifies a follow-up.
        if resolved.is_follow_up:

            active_arguments = {
                **previous_arguments,
                **request_arguments,
            }

        else:

            active_arguments = request_arguments

        return {
            "contextualized_question": (
                contextualized_question
            ),

            "is_follow_up": resolved.is_follow_up,

            "tool_arguments": active_arguments,

            "execution_steps": append_execution_step(
                state,
                "contextualize_question",
            ),
        }

    return contextualize_question_node

def normalize_question(
    state: NexusFlowAnalyticsState,
) -> dict:

    source_question = (
        state.get("contextualized_question")
        or state["question"]
    )

    normalized = " ".join(
        source_question.split()
    )

    if not normalized:
        raise ValueError(
            "Question cannot be empty."
        )

    return {
        "normalized_question": normalized,
        "execution_steps": append_execution_step(
            state,
            "normalize_question",
        ),
    }


def classify_intent_node(
    state: NexusFlowAnalyticsState
) -> dict:

    classification = classify_user_intent(
        state["normalized_question"]
    )

    return {
        "intent": classification.intent,

        "classification_reason": (
            classification.reason
        ),

        "requires_knowledge": (
            classification.requires_knowledge
        ),

        "execution_steps": append_execution_step(
            state,
            "classify_intent",
        ),
    }


def route_after_classification(
    state: NexusFlowAnalyticsState
):

    intent = state["intent"]

    # Analytics requests, including hybrid requests,
    # execute analytics first.
    if intent in INTENT_TO_TOOL:

        return "extract_analytics_filters"

    # Knowledge-only requests go directly to RAG.
    if intent == "knowledge_question":

        return "rag_execution"

    non_analytics_routes = {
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

def route_after_analytics(
    state: NexusFlowAnalyticsState,
):

    if state.get("status") in {
        "tool_execution_failed",
        "needs_clarification",
        "filter_extraction_failed",
    }:
        return "finalize_response"

    if state["requires_knowledge"]:
        return "rag_execution"

    return "finalize_response"

BUSINESS_TIMEZONE = ZoneInfo("Asia/Kolkata")


def resolve_salesperson_id(db: Session, salesperson_name: str) -> int:
    normalized_name = salesperson_name.strip().casefold()

    statement = (
        select(UserModel.user_id)
        .where(
            func.lower(UserModel.full_name) == normalized_name,
            UserModel.role == "sales_rep",
        )
    )

    matches = db.execute(statement).all()

    if len(matches) != 1:
        raise ValueError(
            f"Could not uniquely identify salesperson '{salesperson_name}'. "
            "Please provide the exact salesperson name."
        )

    return matches[0][0]


def resolve_product_id(db: Session, product_name: str) -> int:
    normalized_name = product_name.strip().casefold()

    statement = (
        select(ProductModel.product_id)
        .where(
            or_(
                func.lower(ProductModel.product_name) == normalized_name,
                func.lower(ProductModel.sku) == normalized_name,
            )
        )
    )

    matches = db.execute(statement).all()

    if len(matches) != 1:
        raise ValueError(
            f"Could not uniquely identify product '{product_name}'. "
            "Please provide the exact product name or SKU."
        )

    return matches[0][0]

def create_analytics_filter_extraction_node(
    db: Session,
    provider,
):

    async def extract_analytics_filters(
        state: NexusFlowAnalyticsState,
    ) -> dict:

        intent = state["intent"]

        current_arguments = dict(
            state.get("tool_arguments") or {}
        )

        request_arguments = dict(
            state.get("request_tool_arguments") or {}
        )

        # Without a provider, we can only use filters explicitly
        # supplied by the API caller. Never silently run an
        # unfiltered query because extraction was unavailable.
        if provider is None:

            extracted_arguments = {}

            if (
                not current_arguments
                and intent != "sales_target_analytics"
            ):
                return {
                    "status": "filter_extraction_unavailable",
                    "route": "clarification_required",
                    "response_message": (
                        "I could not safely identify the analytics "
                        "filters. Please provide the required filters "
                        "or configure the structured LLM provider."
                    ),
                    "execution_steps": append_execution_step(
                        state,
                        "filter_extraction_unavailable",
                    ),
                }

        else:

            reference_date = (
                datetime.now(BUSINESS_TIMEZONE).date()
            )

            prompt_payload = {
                "standalone_question": state["normalized_question"],
                "intent": intent,
                "reference_date": reference_date.isoformat(),
                "timezone": "Asia/Kolkata",
            }

            try:
                response = await provider.generate_structured(
                    prompt=json.dumps(
                        prompt_payload,
                        ensure_ascii=False,
                    ),
                    output_model=AnalyticsFilterExtraction,
                    instructions=(
                        ANALYTICS_FILTER_EXTRACTION_INSTRUCTIONS
                    ),
                )

                extracted = response.data

                extracted_arguments = {}

                # Region is supported by all six analytics tools.
                if extracted.region:
                    extracted_arguments["region"] = extracted.region

                # Booking and win-rate reporting periods.
                if intent in {
                    "bookings_analytics",
                    "sales_performance",
                }:
                    if extracted.start_date is not None:
                        extracted_arguments["start_date"] = (
                            extracted.start_date.isoformat()
                        )

                    if extracted.end_date is not None:
                        extracted_arguments["end_date"] = (
                            extracted.end_date.isoformat()
                        )

                # Exact target reporting period.
                if intent == "sales_target_analytics":
                    if extracted.period_start is not None:
                        extracted_arguments["period_start"] = (
                            extracted.period_start.isoformat()
                        )

                    if extracted.period_end is not None:
                        extracted_arguments["period_end"] = (
                            extracted.period_end.isoformat()
                        )

                # Account status.
                if (
                    intent == "account_analytics"
                    and extracted.account_status is not None
                ):
                    extracted_arguments["account_status"] = (
                        extracted.account_status
                    )

                # Resolve a named salesperson to a real database ID.
                owner_supported_intents = {
                    "bookings_analytics",
                    "account_analytics",
                    "sales_performance",
                    "sales_target_analytics",
                }

                if extracted.salesperson:

                    if intent not in owner_supported_intents:
                        raise ValueError(
                            "Filtering by salesperson is not supported "
                            "for this analytics request."
                        )

                    if request_arguments.get("owner_id") is None:
                        extracted_arguments["owner_id"] = (
                            resolve_salesperson_id(
                                db,
                                extracted.salesperson,
                            )
                        )

                # Resolve a product name or SKU to a real product ID.
                if extracted.product:

                    if intent != "sales_performance":
                        raise ValueError(
                            "Product filtering is not supported "
                            "for this analytics request."
                        )

                    if not request_arguments.get("product_ids"):
                        extracted_arguments["product_ids"] = [
                            resolve_product_id(
                                db,
                                extracted.product,
                            )
                        ]

            except Exception:
                logger.exception(
                    "Analytics filter extraction failed. Intent: %s",
                    intent,
                )

                return {
                    "status": "filter_extraction_failed",
                    "route": "clarification_required",
                    "error_message": (
                        "Analytics filters could not be safely extracted."
                    ),
                    "response_message": (
                        "I could not safely identify one or more filters. "
                        "Please check the region, reporting period, "
                        "salesperson, or product name."
                    ),
                    "execution_steps": append_execution_step(
                        state,
                        "filter_extraction_failed",
                    ),
                }

        # Merge in this order:
        # 1. Existing arguments, including inherited follow-up filters.
        # 2. Newly extracted natural-language filters.
        # 3. Explicit non-null API arguments, which take precedence.
        merged_arguments = {
            **current_arguments,
            **extracted_arguments,
        }

        for key, value in request_arguments.items():

            if value is not None and value != [] and value != "":
                merged_arguments[key] = value

        # Quota analytics requires an exact reporting period.
        # Never let the executor run without both dates.
        if intent == "sales_target_analytics":

            if (
                not merged_arguments.get("period_start")
                or not merged_arguments.get("period_end")
            ):
                return {
                    "tool_arguments": merged_arguments,
                    "status": "needs_clarification",
                    "route": "clarification_required",
                    "response_message": (
                        "Which exact sales target reporting period should I use? "
                        "Please provide the exact start and end dates that match "
                        "the configured targets."
                    ),
                    "execution_steps": append_execution_step(
                        state,
                        "quota_period_clarification",
                    ),
                }

        return {
            "tool_arguments": merged_arguments,
            "status": "filters_extracted",
            "execution_steps": append_execution_step(
                state,
                "extract_analytics_filters",
            ),
        }

    return extract_analytics_filters

def route_after_filter_extraction(
    state: NexusFlowAnalyticsState,
):
    if state.get("status") in {
        "filter_extraction_failed",
        "filter_extraction_unavailable",
        "needs_clarification",
    }:
        return "finalize_response"

    return "analytics_execution"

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

        if tool_name == "get_salesperson_performance":
            if not arguments.get("period_start") or not arguments.get("period_end"):
                message = (
                    "Which exact sales target reporting period should I use? "
                    "Please provide the exact start and end dates that match "
                    "the configured targets."
                )

                return {
                    "tool_name": tool_name,
                    "tool_arguments": arguments,
                    "route": "clarification_required",
                    "status": "needs_clarification",
                    "analytics_result": None,
                    "error_message": "",
                    "response_message": message,
                    "execution_steps": append_execution_step(
                        state,
                        "request_quota_period_clarification",
                    ),
                }

        try:
            logger.info(
                "Executing analytics tool=%s arguments=%s",
                tool_name,
                arguments,
            )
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
                "execution_steps": append_execution_step(
                    state,
                    "execute_analytics_tool",
                ),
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

def create_rag_execution_node(
    db: Session,
    embedding_service: EmbeddingService | None,
    access_context: DocumentAccessContext | None,
    top_k: int = 5,
):

    async def execute_rag_node(
        state: NexusFlowAnalyticsState,
    ) -> dict:

        # Fail closed if required dependencies are missing.
        if embedding_service is None:
            raise RuntimeError(
                "Embedding service is not configured."
            )

        if access_context is None:
            raise PermissionError(
                "Document access context is required."
            )

        # Retrieve relevant internal documents.
        retrieved_chunks = await semantic_search(
            db=db,
            embedding_service=embedding_service,
            query=(
                state.get("contextualized_question")
                or state["normalized_question"]
            ),
            top_k=top_k,
            access_context=access_context,
        )

        return {
            "retrieved_chunks": retrieved_chunks,

            "route": "knowledge_question",

            "status": (
                "rag_retrieved"
                if retrieved_chunks
                else "no_relevant_documents"
            ),

            "response_message": (
                f"Retrieved {len(retrieved_chunks)} "
                "relevant document chunks."
            ),

            "execution_steps": append_execution_step(
                state,
                "retrieve_knowledge",
            ),
        }

    return execute_rag_node

def create_rag_answer_node(provider):

    async def generate_rag_answer_node(
        state: NexusFlowAnalyticsState,
    ) -> dict:

        if provider is None:
            raise RuntimeError(
                "LLM provider is not configured."
            )

        question = (
            state.get("contextualized_question")
            or state["normalized_question"]
        )

        retrieved_chunks = (
            state.get("retrieved_chunks") or []
        )

        analytics_result = state.get(
            "analytics_result"
        )

        # Hybrid request: analytics + document evidence.
        if analytics_result is not None:

            rag_result = await generate_hybrid_answer(
                provider=provider,
                question=question,
                analytics_result=analytics_result,
                analytics_tool_name=state["tool_name"],
                analytics_arguments=state["tool_arguments"],
                retrieved_chunks=retrieved_chunks,
            )

            execution_step = "generate_hybrid_answer"

        # Knowledge-only request: document evidence.
        else:

            rag_result = await generate_grounded_answer(
                provider=provider,
                question=question,
                retrieved_chunks=retrieved_chunks,
            )

            execution_step = "generate_grounded_answer"

        insufficient_evidence = (
            rag_result["insufficient_evidence"]
        )

        return {
            "rag_result": rag_result,

            "status": (
                "insufficient_evidence"
                if insufficient_evidence
                else "completed"
            ),

            "response_message": (
                "The hybrid business answer was generated."
                if analytics_result is not None
                else "The grounded knowledge answer was generated."
            ),

            "execution_steps": append_execution_step(
                state,
                execution_step,
            ),
        }

    return generate_rag_answer_node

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

def finalize_response_node(
    state: NexusFlowAnalyticsState,
) -> dict:

    rag_result = state.get("rag_result") or {}

    analytics_result = state.get("analytics_result")

    question = (
        state.get("contextualized_question")
        or state.get("normalized_question")
        or state.get("question", "")
    )

    # Priority 1: RAG or hybrid answer.
    if rag_result.get("answer"):

        final_answer = rag_result["answer"]

    # Priority 2: Pipeline stage analytics.
    if rag_result.get("answer"):
        final_answer = rag_result["answer"]

    elif analytics_result is not None and state.get("tool_name"):
        final_answer = build_analytics_answer(
            question=question,
            tool_name=state["tool_name"],
            analytics_result=analytics_result,
        )

    else:
        final_answer = (
            state.get("response_message")
            or "The request could not be completed."
        )

    return {
        "final_answer": final_answer,

        "messages": [
            AIMessage(content=final_answer)
        ],

        "execution_steps": append_execution_step(
            state,
            "finalize_response",
        ),
    }

def build_day38_graph(
    db: Session,
    embedding_service: EmbeddingService | None = None,
    access_context: DocumentAccessContext | None = None,
    provider=None,
    checkpointer=None,
):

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

    builder.add_node(
        "rag_execution",
        create_rag_execution_node(
            db=db,
            embedding_service=embedding_service,
            access_context=access_context,
            top_k=5,
        ),
    )

    builder.add_node(
        "generate_rag_answer",
        create_rag_answer_node(
            provider=provider
        ),
    )

    builder.add_node(
        "contextualize_question",
        create_contextualize_question_node(
            provider=provider
        ),
    )

    builder.add_node(
        "finalize_response",
        finalize_response_node,
    )

    builder.add_node(
        "extract_analytics_filters",
        create_analytics_filter_extraction_node(
            db=db,
            provider=provider,
        ),
    )

    # Initial transitions.
    builder.add_edge(
        START,
        "contextualize_question",
    )

    builder.add_edge(
        "contextualize_question",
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

    builder.add_conditional_edges(
        "extract_analytics_filters",
        route_after_filter_extraction,
        {
            "analytics_execution": "analytics_execution",
            "finalize_response": "finalize_response",
        },
    )

    # Analytics branch.
    builder.add_conditional_edges(
        "analytics_execution",
        route_after_analytics,
    )

    builder.add_edge(
        "rag_execution",
        "generate_rag_answer",
    )

    # Non-analytics branches.
    for node_name in route_nodes:
        builder.add_edge(
            node_name,
            "finalize_response",
        )
        
    builder.add_edge(
        "generate_rag_answer",
        "finalize_response",
    )

    builder.add_edge(
        "finalize_response",
        END,
    )

    return builder.compile(
        checkpointer=checkpointer
    )

def create_initial_state(
    question: str,
    tool_arguments: dict | None = None,
) -> NexusFlowAnalyticsState:

    return {
        "question": question,

        "contextualized_question": "",
        "normalized_question": "",
        "is_follow_up": False,

        "intent": "",
        "classification_reason": "",
        "requires_knowledge": False,

        "tool_name": "",

        # Current request arguments.
        "request_tool_arguments": tool_arguments or {},

        # Do not initialize tool_arguments here.
        # The contextualization node manages it.

        "analytics_result": None,

        "retrieved_chunks": [],
        "rag_result": None,

        "route": "",
        "status": "",
        "response_message": "",
        "final_answer": "",

        "messages": [
            HumanMessage(content=question)
        ],

        "error_message": "",
        "execution_steps": [],
    }