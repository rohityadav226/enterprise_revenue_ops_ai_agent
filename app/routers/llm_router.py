from typing import Any

from fastapi import APIRouter, Request, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.dependencies import get_current_user
from app.database import get_db

from app.agents.graphs.analytics_graph import (
    build_day38_graph,
    create_initial_state,
)

from app.services.rag.access_control import (
    create_document_access_context,
)

from app.services.llm.tool_executor import (
    make_json_safe,
)

from uuid import UUID, uuid4
from datetime import datetime, timezone
from app.models import ConversationModel
import logging

# logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/llm",
    tags=["LLM"],
)


class LLMQuestionRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    tool_arguments: dict[str, Any] = Field(
        default_factory=dict
    )

    thread_id: UUID | None = None


# Keep your existing /test endpoint here.

@router.post("/test")
async def test_llm(
    request: Request,
    current_user=Depends(get_current_user),
):

    provider = request.app.state.llm_provider

    result = await provider.generate(
        "Explain open pipeline in one sentence."
    )

    return {
        "answer": result.text,
        "model": result.model,
        "request_id": result.request_id,
        "latency_ms": result.latency_ms,
        "usage": {
            "input_tokens": result.usage.input_tokens,
            "output_tokens": result.usage.output_tokens,
            "total_tokens": result.usage.total_tokens,
            "estimated_cost_usd": (
                str(result.usage.estimated_cost_usd)
                if result.usage.estimated_cost_usd is not None
                else None
            ),
        },
    }

@router.post("/ask")
async def ask_llm(
    payload: LLMQuestionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    # 1. Retrieve shared services.
    provider = request.app.state.llm_provider

    embedding_service = (
        request.app.state.embedding_service
    )

    checkpointer = request.app.state.checkpointer

    # 2. Generate or validate conversation thread.
    if payload.thread_id is None:

        thread_id = str(uuid4())

        conversation = ConversationModel(
            thread_id=thread_id,
            user_id=current_user.user_id,
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    else:

        thread_id = str(payload.thread_id)

        conversation = (
            db.query(ConversationModel)
            .filter(
                ConversationModel.thread_id == thread_id,
                ConversationModel.user_id == current_user.user_id,
            )
            .first()
        )

        if conversation is None:

            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

    # 3. Construct trusted document permissions.
    access_context = create_document_access_context(
        subject_id=current_user.user_id,
        role_names=[current_user.role],
    )

    # 4. Build the persistent LangGraph.
    graph = build_day38_graph(
        db=db,
        embedding_service=embedding_service,
        access_context=access_context,
        provider=provider,
        checkpointer=checkpointer,
    )

    # 5. Prepare graph input.
    initial_state = create_initial_state(
        question=payload.question,
        tool_arguments=payload.tool_arguments,
    )

    # 6. Configure the conversation thread.
    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    # 7. Execute graph with persistent state.
    result = await graph.ainvoke(
        initial_state,
        config=config,
    )

    # 8. Update conversation activity.
    conversation.updated_at = datetime.now(timezone.utc)

    db.add(conversation)
    db.commit()

    # 9. Extract final answer.
    rag_result = result.get("rag_result") or {}

    answer = (
        result.get("final_answer")
        or rag_result.get("answer")
        or result.get("response_message")
    )

    # 10. Return conversation identity and result.
    return {
        "thread_id": thread_id,

        "question": payload.question,

        "answer": answer,

        "is_follow_up": result.get("is_follow_up", False),
        "contextualized_question": result.get(
            "contextualized_question"
        ),

        "intent": result.get("intent"),

        "status": result.get("status"),

        "analytics_result": make_json_safe(
            result.get("analytics_result")
        ),

        "citations": rag_result.get(
            "citations",
            [],
        ),

        "source_ids": rag_result.get(
            "source_ids",
            [],
        ),

        "insufficient_evidence": rag_result.get(
            "insufficient_evidence"
        ),

        "tool_name": result.get("tool_name"),

        "execution_steps": result.get(
            "execution_steps",
            [],
        ),
    }

@router.get("/conversations/{thread_id}")
async def get_conversation_history(
    thread_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    # logger.info(
    #     "Creating conversation: thread_id=%s, user_id=%s",
    #     thread_id,
    #     current_user.user_id,
    # )
    # 1. Verify that this conversation belongs to the user.
    conversation = (
        db.query(ConversationModel)
        .filter(
            ConversationModel.thread_id == str(thread_id),
            ConversationModel.user_id == current_user.user_id,
        )
        .first()
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )
    
    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    # 2. Retrieve application dependencies.
    provider = request.app.state.llm_provider
    embedding_service = request.app.state.embedding_service
    checkpointer = request.app.state.checkpointer

    # 3. Reconstruct the trusted access context.
    access_context = create_document_access_context(
        subject_id=current_user.user_id,
        role_names=[current_user.role],
    )

    # 4. Build the graph with its checkpointer.
    graph = build_day38_graph(
        db=db,
        embedding_service=embedding_service,
        access_context=access_context,
        provider=provider,
        checkpointer=checkpointer,
    )

    # 5. Load checkpoint state for this thread.
    config = {
        "configurable": {
            "thread_id": str(thread_id),
        }
    }

    snapshot = await graph.aget_state(config)

    # 6. Extract persisted messages.
    saved_messages = (
        snapshot.values.get("messages", [])
        if snapshot and snapshot.values
        else []
    )

    messages = []

    for message in saved_messages:

        if message.type == "human":
            role = "user"

        elif message.type == "ai":
            role = "assistant"

        else:
            continue

        messages.append({
            "role": role,
            "content": make_json_safe(
                message.content
            ),
        })

    # 7. Return conversation history.
    return {
        "thread_id": str(thread_id),

        "created_at": conversation.created_at,

        "updated_at": conversation.updated_at,

        "messages": messages,
    }