
import json
from typing import Any, TypedDict

from sqlalchemy.orm import Session

from langgraph.graph import START, END, StateGraph

from app.models import UserModel

from app.schemas.proposals import (
    ProposalGenerationRequest,
    SalesActivityProposalCreate,
    SalesActivityProposalDraft,
)

from app.prompts.proposal_prompts import (
    PROPOSAL_GENERATION_INSTRUCTIONS,
)

from app.services.proposal_service import (
    get_proposal_generation_context,
    create_proposal,
)


class ProposalGenerationState(TypedDict):

    # User instruction
    instruction: str

    # Trusted API identifiers
    account_id: int
    opportunity_id: int | None
    contact_id: int | None
    owner_id: int

    # Retrieved business context
    business_context: dict[str, Any]

    # LLM-generated draft
    draft: dict[str, Any]

    # Persisted proposal
    proposal_id: str
    proposal_status: str

    # Execution information
    response_message: str
    execution_steps: list[str]


def append_step(
    state: ProposalGenerationState,
    step: str,
) -> list[str]:

    return [
        *state.get("execution_steps", []),
        step,
    ]


def create_load_proposal_context_node(
    db: Session,
    actor: UserModel,
):

    def load_proposal_context(
        state: ProposalGenerationState,
    ) -> dict:

        request_data = ProposalGenerationRequest(
            instruction=state["instruction"],
            account_id=state["account_id"],
            opportunity_id=state["opportunity_id"],
            contact_id=state["contact_id"],
            owner_id=state["owner_id"],
        )

        context = get_proposal_generation_context(
            db=db,
            request_data=request_data,
            actor=actor,
        )

        return {
            "business_context": context,

            "execution_steps": append_step(
                state,
                "load_proposal_context",
            ),
        }

    return load_proposal_context


def create_generate_proposal_draft_node(
    provider,
):

    async def generate_proposal_draft(
        state: ProposalGenerationState,
    ) -> dict:

        if provider is None:
            raise RuntimeError(
                "LLM provider is not configured."
            )

        prompt_payload = {
            "user_instruction": state["instruction"],
            "business_context": state["business_context"],
        }

        response = await provider.generate_structured(
            prompt=json.dumps(
                prompt_payload,
                ensure_ascii=False,
            ),
            output_model=SalesActivityProposalDraft,
            instructions=PROPOSAL_GENERATION_INSTRUCTIONS,
        )

        draft = response.data

        return {
            "draft": draft.model_dump(
                mode="json"
            ),

            "execution_steps": append_step(
                state,
                "generate_proposal_draft",
            ),
        }

    return generate_proposal_draft


def create_persist_pending_proposal_node(
    db: Session,
    actor: UserModel,
):

    def persist_pending_proposal(
        state: ProposalGenerationState,
    ) -> dict:

        proposal_data = SalesActivityProposalCreate(
            account_id=state["account_id"],
            opportunity_id=state["opportunity_id"],
            contact_id=state["contact_id"],
            owner_id=state["owner_id"],

            activity_type=state["draft"]["activity_type"],
            subject=state["draft"]["subject"],
            notes=state["draft"]["notes"],
            due_at=state["draft"]["due_at"],
        )

        proposal = create_proposal(
            db=db,
            proposal_data=proposal_data,
            actor=actor,
        )

        return {
            "proposal_id": proposal.proposal_id,
            "proposal_status": proposal.status,

            "response_message": (
                "Sales activity proposal created successfully. "
                "It is pending human approval."
            ),

            "execution_steps": append_step(
                state,
                "persist_pending_proposal",
            ),
        }

    return persist_pending_proposal


def build_proposal_graph(
    db: Session,
    provider,
    actor: UserModel,
):

    builder = StateGraph(
        ProposalGenerationState
    )

    builder.add_node(
        "load_proposal_context",
        create_load_proposal_context_node(
            db=db,
            actor=actor,
        ),
    )

    builder.add_node(
        "generate_proposal_draft",
        create_generate_proposal_draft_node(
            provider=provider,
        ),
    )

    builder.add_node(
        "persist_pending_proposal",
        create_persist_pending_proposal_node(
            db=db,
            actor=actor,
        ),
    )

    builder.add_edge(
        START,
        "load_proposal_context",
    )

    builder.add_edge(
        "load_proposal_context",
        "generate_proposal_draft",
    )

    builder.add_edge(
        "generate_proposal_draft",
        "persist_pending_proposal",
    )

    builder.add_edge(
        "persist_pending_proposal",
        END,
    )

    return builder.compile()


def create_proposal_initial_state(
    payload: ProposalGenerationRequest,
) -> ProposalGenerationState:

    return {
        "instruction": payload.instruction,

        "account_id": payload.account_id,
        "opportunity_id": payload.opportunity_id,
        "contact_id": payload.contact_id,
        "owner_id": payload.owner_id,

        "business_context": {},
        "draft": {},

        "proposal_id": "",
        "proposal_status": "",

        "response_message": "",

        "execution_steps": [],
    }
