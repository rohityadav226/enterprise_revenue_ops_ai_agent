from uuid import UUID
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
    Request,
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user

from app.schemas.proposals import (
    ProposalStatus,
    SalesActivityProposalCreate,
    SalesActivityProposalRead,
    SalesActivityProposalApproval,
    SalesActivityProposalRejection,
    ProposalGenerationRequest,
    ProposalGenerationResponse,
)

from app.services.proposal_service import (
    create_proposal,
    get_proposal,
    list_proposals,
    approve_proposal,
    reject_proposal,
    ProposalServiceError,
    ProposalNotFoundError,
    ProposalPermissionError,
    ProposalConflictError,
    ProposalValidationError,
)
from app.agents.graphs.proposal_graph import (
    build_proposal_graph,
    create_proposal_initial_state,
)

from app.services.llm.openai_provider import (
    LLMServiceError,
)

router = APIRouter(
    prefix="/proposals",
    tags=["Sales Activity Proposals"],
)


# ---------------------------------------------------------
# Service exception mapping
# ---------------------------------------------------------

def handle_proposal_error(exc: ProposalServiceError) -> None:

    if isinstance(exc, ProposalNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found.",
        ) from exc

    if isinstance(exc, ProposalPermissionError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ProposalConflictError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ProposalValidationError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Proposal operation could not be completed.",
    ) from exc


# ---------------------------------------------------------
# Create proposal
# ---------------------------------------------------------

@router.post(
    "",
    response_model=SalesActivityProposalRead,
    status_code=status.HTTP_201_CREATED,
)
def create_sales_activity_proposal(
    payload: SalesActivityProposalCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    try:
        return create_proposal(
            db=db,
            proposal_data=payload,
            actor=current_user,
        )

    except ProposalServiceError as exc:
        handle_proposal_error(exc)


# ---------------------------------------------------------
# List proposals
# ---------------------------------------------------------

@router.get(
    "",
    response_model=list[SalesActivityProposalRead],
)
def get_sales_activity_proposals(
    proposal_status: ProposalStatus | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    try:
        return list_proposals(
            db=db,
            actor=current_user,
            status=proposal_status,
            limit=limit,
            offset=offset,
        )

    except ProposalServiceError as exc:
        handle_proposal_error(exc)


# ---------------------------------------------------------
# Retrieve individual proposal
# ---------------------------------------------------------

@router.get(
    "/{proposal_id}",
    response_model=SalesActivityProposalRead,
)
def get_sales_activity_proposal(
    proposal_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    try:
        return get_proposal(
            db=db,
            proposal_id=str(proposal_id),
            actor=current_user,
        )

    except ProposalServiceError as exc:
        handle_proposal_error(exc)


# ---------------------------------------------------------
# Approve proposal
# ---------------------------------------------------------

@router.post(
    "/{proposal_id}/approve",
    response_model=SalesActivityProposalRead,
)
def approve_sales_activity_proposal(
    proposal_id: UUID,
    payload: SalesActivityProposalApproval | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    try:
        return approve_proposal(
            db=db,
            proposal_id=str(proposal_id),
            reviewer=current_user,
            decision_note=(
                payload.decision_note
                if payload is not None
                else None
            ),
        )

    except ProposalServiceError as exc:
        handle_proposal_error(exc)


# ---------------------------------------------------------
# Reject proposal
# ---------------------------------------------------------

@router.post(
    "/{proposal_id}/reject",
    response_model=SalesActivityProposalRead,
)
def reject_sales_activity_proposal(
    proposal_id: UUID,
    payload: SalesActivityProposalRejection,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    try:
        return reject_proposal(
            db=db,
            proposal_id=str(proposal_id),
            reviewer=current_user,
            decision_note=payload.decision_note,
        )

    except ProposalServiceError as exc:
        handle_proposal_error(exc)


@router.post(
    "/generate",
    response_model=ProposalGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_sales_activity_proposal(
    payload: ProposalGenerationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    provider = request.app.state.llm_provider

    graph = build_proposal_graph(
        db=db,
        provider=provider,
        actor=current_user,
    )

    initial_state = create_proposal_initial_state(
        payload
    )

    try:

        result = await graph.ainvoke(
            initial_state
        )

        proposal = get_proposal(
            db=db,
            proposal_id=result["proposal_id"],
            actor=current_user,
        )

        return {
            "message": result["response_message"],
            "proposal": proposal,
            "execution_steps": result["execution_steps"],
        }

    except ProposalServiceError as exc:
        handle_proposal_error(exc)

    except LLMServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Proposal draft generation failed. "
                "No proposal was created."
            ),
        ) from exc
