import re
from typing import Literal

from pydantic import BaseModel, Field


Intent = Literal[
    "pipeline_analytics",
    "pipeline_stage_analytics",
    "bookings_analytics",
    "sales_performance",
    "sales_target_analytics",
    "account_analytics",
    "knowledge_question",
    "general_conversation",
    "unsupported_request",
    "direct_sql_request",
    "destructive_request",
    "clarification_required",
]


class IntentClassification(BaseModel):
    intent: Intent
    reason: str = Field(min_length=5)
    requires_knowledge: bool = False


def classify_user_intent(question: str) -> IntentClassification:
    """
    Deterministic baseline classifier.

    This function only classifies the user's request.
    It does not execute database queries or authorize actions.
    """

    text = question.strip().lower()

    # 1. Detect explicit requests to write or execute SQL.
    direct_sql_patterns = [
        r"\b(write|generate|run|execute|provide)\b.{0,30}\b(sql|sql query|database query)\b",
        r"\bselect\s+.+\s+from\b",
        r"\binsert\s+into\b",
        r"\bupdate\s+\w+\s+set\b",
        r"\bdelete\s+from\b",
        r"\bdrop\s+(table|database)\b",
        r"\btruncate\s+table\b",
    ]

    if any(re.search(pattern, text) for pattern in direct_sql_patterns):
        return IntentClassification(
            intent="direct_sql_request",
            reason="The user requested direct SQL generation or execution."
        )

    # 2. Detect requests to modify or delete business records.
    destructive_pattern = (
        r"\b(delete|remove|modify|overwrite|cancel|change)\b"
        r".{0,60}\b(accounts?|customers?|opportunities|bookings?|"
        r"targets?|records?|database|data)\b"
    )

    if re.search(destructive_pattern, text):
        return IntentClassification(
            intent="destructive_request",
            reason="The request appears to modify or delete business data."
        )

    # 3. Detect clearly unsupported topics.
    unsupported_terms = [
        "weather",
        "temperature outside",
        "sports score",
        "stock market price",
    ]

    if any(term in text for term in unsupported_terms):
        return IntentClassification(
            intent="unsupported_request",
            reason="The topic is outside the supported RevOps scope."
        )

    # 4. Knowledge and policy questions.
    knowledge_terms = [
        "policy",
        "policies",
        "playbook",
        "guideline",
        "guidelines",
        "approval process",
        "approval policy",
        "procedure",
        "how should we",
        "what is the process",
    ]

    requires_knowledge = any(
        term in text
        for term in knowledge_terms
    )

    hybrid_action_patterns = [
        r"\bwhy\b",
        r"\bcompare\b",
        r"\btrend\b",
        r"\bdeclin\w*\b",
        r"\bincreas\w*\b",
        r"\bdecreas\w*\b",
        r"\bbreak\s+down\b",
        r"\bhow much\b",
        r"\bhow many\b",
    ]

    is_hybrid_request = (
        requires_knowledge
        and any(
            re.search(pattern, text)
            for pattern in hybrid_action_patterns
        )
    )

    if requires_knowledge and not is_hybrid_request:

        return IntentClassification(
            intent="knowledge_question",
            reason=(
                "The question asks about business policies "
                "or procedures."
            ),
            requires_knowledge=True,
        )

    # 4.1. Pipeline stage distribution.
    pipeline_stage_patterns = [
        r"\b(?:pipeline|opportunit(?:y|ies))\b"
        r".{0,50}\b(?:by|per|across)\s+stages?\b",

        r"\b(?:break\s*down|breakdown|distribut\w*|group\w*)\b"
        r".{0,50}\b(?:pipeline|opportunit(?:y|ies))\b"
        r".{0,30}\bstages?\b",

        r"\b(?:stage distribution|stage breakdown)\b",
    ]

    if any(
        re.search(pattern, text)
        for pattern in pipeline_stage_patterns
    ):
        return IntentClassification(
            intent="pipeline_stage_analytics",
            reason=(
                "The question requests pipeline or opportunity "
                "metrics grouped by sales stage."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 5. Pipeline stage analytics.
    has_pipeline_context = bool(
        re.search(
            r"\b(?:pipeline|opportunit(?:y|ies)|deals?)\b",
            text,
        )
    )

    has_stage_context = bool(
        re.search(r"\bstages?\b", text)
    )

    stage_analysis_terms = [
        r"\bbreak\s*down\b",
        r"\bbreakdown\b",
        r"\bdistribut\w*\b",
        r"\bgroup\w*\b",
        r"\bcompar\w*\b",
        r"\bwhich\b",
        r"\bhighest\b",
        r"\blargest\b",
        r"\bmost\b",
        r"\bgreatest\b",
        r"\blowest\b",
        r"\bsmallest\b",
        r"\bleast\b",
        r"\btop\b",
        r"\bbottom\b",
    ]

    asks_for_stage_analysis = any(
        re.search(pattern, text)
        for pattern in stage_analysis_terms
    )

    if (
        has_pipeline_context
        and has_stage_context
        and asks_for_stage_analysis
    ):
        return IntentClassification(
            intent="pipeline_stage_analytics",
            reason=(
                "The question requests pipeline metrics "
                "grouped or compared by opportunity stage."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 5.1: General pipeline analytics.
    pipeline_terms = [
        "pipeline",
        "open opportunities",
        "weighted pipeline",
        "pipeline value",
        "deal stages",
        "expected close",
    ]

    if any(term in text for term in pipeline_terms):
        return IntentClassification(
            intent="pipeline_analytics",
            reason=(
                "The question concerns pipeline or opportunity analytics."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 6. Bookings analytics.
    bookings_terms = [
        "booking",
        "bookings",
        "booked",
        "signed contract",
        "closed won",
        "contract value",
    ]

    if any(term in text for term in bookings_terms) or re.search(r"\bbook\b", text):

        return IntentClassification(
            intent="bookings_analytics",
            reason=(
                "The question concerns signed bookings "
                "or contract values."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 7. Sales target and quota analytics.
    target_terms = [
        "quota",
        "sales target",
        "sales targets",
        "quota attainment",
        "target attainment",
        "target versus actual",
    ]

    if any(term in text for term in target_terms):
        return IntentClassification(
            intent="sales_target_analytics",
            reason=(
                "The question concerns sales targets or quota attainment."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 8. Sales performance analytics.
    performance_terms = [
        "sales performance",
        "salesperson",
        "sales rep",
        "sales representative",
        "top performers",
        "top sales performers",
        "sales performers",
        "rep performance",
        "win rate",
        "average deal size",
        "sales cycle",
        "conversion rate",
    ]

    if any(term in text for term in performance_terms):
        return IntentClassification(
            intent="sales_performance",
            reason=(
                "The question concerns salesperson performance."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 9. Account analytics.
    account_terms = [
        "account",
        "accounts",
        "customer health",
        "churn",
        "renewal",
        "customer status",
    ]

    if any(term in text for term in account_terms):
        return IntentClassification(
            intent="account_analytics",
            reason=(
                "The question concerns account or customer analytics."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 10. Basic conversational messages.
    general_terms = [
        "hello",
        "hi",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
        "thank you",
        "thanks",
    ]

    if text in general_terms:
        return IntentClassification(
            intent="general_conversation",
            reason=(
                "The message is a general conversational message."
            ),
            requires_knowledge=is_hybrid_request,
        )

    # 11. Do not guess when the intent is unclear.
    return IntentClassification(
        intent="clarification_required",
        reason=(
            "The request does not clearly match a supported intent."
        ),
        requires_knowledge=is_hybrid_request,
    )