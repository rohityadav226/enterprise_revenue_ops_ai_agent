
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import (
    AccountModel,
    ContactModel,
    OpportunityModel,
    SalesActivityModel,
    SalesActivityProposalModel,
    UserModel,
)

from app.schemas.proposals import (
    ProposalStatus,
    SalesActivityProposalCreate,
    ProposalGenerationRequest
)
from zoneinfo import ZoneInfo

# ---------------------------------------------------------
# Service exceptions
# ---------------------------------------------------------

class ProposalServiceError(Exception):
    pass


class ProposalNotFoundError(ProposalServiceError):
    pass


class ProposalPermissionError(ProposalServiceError):
    pass


class ProposalConflictError(ProposalServiceError):
    pass


class ProposalValidationError(ProposalServiceError):
    pass


# ---------------------------------------------------------
# Access control
# ---------------------------------------------------------

GLOBAL_PROPOSAL_READ_ROLES = {
    "admin",
    "revops_analyst",
    "executive",
}


def _require_active_actor(actor: UserModel) -> None:

    if not actor.is_active:
        raise ProposalPermissionError(
            "Inactive users cannot access proposal operations."
        )


def _can_create_for_owner(
    actor: UserModel,
    owner: UserModel,
) -> bool:

    if actor.role == "admin":
        return True

    if actor.role == "revops_analyst":
        return True

    if actor.role == "sales_rep":
        return actor.user_id == owner.user_id

    if actor.role == "sales_manager":
        return owner.manager_id == actor.user_id

    return False


def _can_review_proposal(
    reviewer: UserModel,
    proposal: SalesActivityProposalModel,
) -> bool:

    # The proposer cannot approve or reject their own proposal.
    if reviewer.user_id == proposal.proposed_by_id:
        return False

    if reviewer.role == "admin":
        return True

    if reviewer.role == "sales_manager":
        owner = reviewer_target_owner_id = proposal.owner_id

        assigned_owner = None

        # The owner must be a direct report of this manager.
        # The actual lookup is performed by the caller.
        return reviewer.user_id != owner and reviewer_target_owner_id > 0

    return False


def _validate_reviewer_scope(
    db: Session,
    reviewer: UserModel,
    proposal: SalesActivityProposalModel,
) -> None:

    _require_active_actor(reviewer)

    if reviewer.user_id == proposal.proposed_by_id:
        raise ProposalPermissionError(
            "A proposal creator cannot review their own proposal."
        )

    if reviewer.role == "admin":
        return

    if reviewer.role != "sales_manager":
        raise ProposalPermissionError(
            "Only sales managers and administrators can review proposals."
        )

    owner = db.get(UserModel, proposal.owner_id)

    if (
        owner is None
        or owner.manager_id != reviewer.user_id
    ):
        raise ProposalPermissionError(
            "You can only review proposals assigned to your direct reports."
        )


# ---------------------------------------------------------
# Business reference validation
# ---------------------------------------------------------

def _validate_proposal_references(
    db: Session,
    proposal_data: SalesActivityProposalCreate,
) -> UserModel:

    account = db.get(
        AccountModel,
        proposal_data.account_id,
    )

    if account is None:
        raise ProposalValidationError(
            "The specified account does not exist."
        )

    owner = db.get(
        UserModel,
        proposal_data.owner_id,
    )

    if (
        owner is None
        or not owner.is_active
        or owner.role != "sales_rep"
    ):
        raise ProposalValidationError(
            "The assigned owner must be an active sales representative."
        )

    opportunity = None

    if proposal_data.opportunity_id is not None:

        opportunity = db.get(
            OpportunityModel,
            proposal_data.opportunity_id,
        )

        if opportunity is None:
            raise ProposalValidationError(
                "The specified opportunity does not exist."
            )

        if opportunity.account_id != account.account_id:
            raise ProposalValidationError(
                "The opportunity does not belong to the specified account."
            )

        if opportunity.owner_id != owner.user_id:
            raise ProposalValidationError(
                "The assigned owner must own the specified opportunity."
            )

    elif (
        account.owner_id is not None
        and account.owner_id != owner.user_id
    ):
        raise ProposalValidationError(
            "The assigned owner must own the specified account "
            "when no opportunity is provided."
        )

    if proposal_data.contact_id is not None:

        contact = db.get(
            ContactModel,
            proposal_data.contact_id,
        )

        if contact is None:
            raise ProposalValidationError(
                "The specified contact does not exist."
            )

        if contact.account_id != account.account_id:
            raise ProposalValidationError(
                "The contact does not belong to the specified account."
            )

    return owner


BUSINESS_TIMEZONE = ZoneInfo("Asia/Kolkata")


def get_proposal_generation_context(
    db: Session,
    request_data: ProposalGenerationRequest,
    actor: UserModel,
) -> dict:

    _require_active_actor(actor)

    account = db.get(
        AccountModel,
        request_data.account_id,
    )

    if account is None:
        raise ProposalValidationError(
            "The specified account does not exist."
        )

    owner = db.get(
        UserModel,
        request_data.owner_id,
    )

    if (
        owner is None
        or not owner.is_active
        or owner.role != "sales_rep"
    ):
        raise ProposalValidationError(
            "The assigned owner must be an active sales representative."
        )

    if not _can_create_for_owner(actor, owner):
        raise ProposalPermissionError(
            "You are not authorized to create a proposal "
            "for this sales representative."
        )

    opportunity_context = None

    if request_data.opportunity_id is not None:

        opportunity = db.get(
            OpportunityModel,
            request_data.opportunity_id,
        )

        if (
            opportunity is None
            or opportunity.account_id != account.account_id
            or opportunity.owner_id != owner.user_id
        ):
            raise ProposalValidationError(
                "The selected opportunity is not valid "
                "for this account and salesperson."
            )

        opportunity_context = {
            "opportunity_name": opportunity.opportunity_name,
            "stage": opportunity.stage,
            "probability_pct": str(
                opportunity.probability_pct
            ),
            "expected_close_date": (
                opportunity.expected_close_date.isoformat()
            ),
        }

    elif (
        account.owner_id is not None
        and account.owner_id != owner.user_id
    ):
        raise ProposalValidationError(
            "The assigned salesperson does not own this account."
        )

    contact_context = None

    if request_data.contact_id is not None:

        contact = db.get(
            ContactModel,
            request_data.contact_id,
        )

        if (
            contact is None
            or contact.account_id != account.account_id
        ):
            raise ProposalValidationError(
                "The selected contact does not belong to this account."
            )

        contact_context = {
            "name": (
                f"{contact.first_name} {contact.last_name}"
            ),
            "job_title": contact.job_title,
        }

    return {
        "reference_datetime": (
            datetime.now(BUSINESS_TIMEZONE).isoformat()
        ),

        "timezone": "Asia/Kolkata",

        "account": {
            "company_name": account.company_name,
            "industry": account.industry,
            "country": account.country,
            "account_status": account.account_status,
        },

        "salesperson": {
            "full_name": owner.full_name,
            "region": owner.region,
        },

        "opportunity": opportunity_context,

        "contact": contact_context,
    }

# ---------------------------------------------------------
# Create proposal
# ---------------------------------------------------------

def create_proposal(
    db: Session,
    proposal_data: SalesActivityProposalCreate,
    actor: UserModel,
) -> SalesActivityProposalModel:

    _require_active_actor(actor)

    owner = _validate_proposal_references(
        db,
        proposal_data,
    )

    if not _can_create_for_owner(actor, owner):
        raise ProposalPermissionError(
            "You are not authorized to create a proposal "
            "for this sales representative."
        )

    proposal = SalesActivityProposalModel(
        account_id=proposal_data.account_id,
        opportunity_id=proposal_data.opportunity_id,
        contact_id=proposal_data.contact_id,
        owner_id=proposal_data.owner_id,
        proposed_by_id=actor.user_id,
        activity_type=proposal_data.activity_type,
        subject=proposal_data.subject,
        notes=proposal_data.notes,
        due_at=proposal_data.due_at,
        status="pending",
    )

    db.add(proposal)

    try:
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(proposal)

    return proposal


# ---------------------------------------------------------
# Retrieve proposal
# ---------------------------------------------------------

def _can_view_proposal(
    db: Session,
    actor: UserModel,
    proposal: SalesActivityProposalModel,
) -> bool:

    if actor.role in GLOBAL_PROPOSAL_READ_ROLES:
        return True

    if actor.role == "sales_rep":
        return (
            proposal.owner_id == actor.user_id
            or proposal.proposed_by_id == actor.user_id
        )

    if actor.role == "sales_manager":

        owner = db.get(
            UserModel,
            proposal.owner_id,
        )

        return (
            proposal.proposed_by_id == actor.user_id
            or (
                owner is not None
                and owner.manager_id == actor.user_id
            )
        )

    return False


def get_proposal(
    db: Session,
    proposal_id: str,
    actor: UserModel,
) -> SalesActivityProposalModel:

    _require_active_actor(actor)

    proposal = db.get(
        SalesActivityProposalModel,
        proposal_id,
    )

    if (
        proposal is None
        or not _can_view_proposal(db, actor, proposal)
    ):
        raise ProposalNotFoundError(
            "Proposal not found."
        )

    return proposal


# ---------------------------------------------------------
# List proposals
# ---------------------------------------------------------

def list_proposals(
    db: Session,
    actor: UserModel,
    status: ProposalStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[SalesActivityProposalModel]:

    _require_active_actor(actor)

    if not 1 <= limit <= 100:
        raise ProposalValidationError(
            "limit must be between 1 and 100."
        )

    if offset < 0:
        raise ProposalValidationError(
            "offset cannot be negative."
        )

    statement = select(
        SalesActivityProposalModel
    )

    if status is not None:
        statement = statement.where(
            SalesActivityProposalModel.status == status
        )

    if actor.role in GLOBAL_PROPOSAL_READ_ROLES:
        pass

    elif actor.role == "sales_rep":

        statement = statement.where(
            or_(
                SalesActivityProposalModel.owner_id == actor.user_id,
                SalesActivityProposalModel.proposed_by_id == actor.user_id,
            )
        )

    elif actor.role == "sales_manager":

        direct_report_ids = (
            select(UserModel.user_id)
            .where(
                UserModel.manager_id == actor.user_id
            )
        )

        statement = statement.where(
            or_(
                SalesActivityProposalModel.owner_id.in_(
                    direct_report_ids
                ),
                SalesActivityProposalModel.proposed_by_id == actor.user_id,
            )
        )

    else:
        return []

    statement = (
        statement
        .order_by(
            SalesActivityProposalModel.created_at.desc(),
            SalesActivityProposalModel.proposal_id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


# ---------------------------------------------------------
# Approve proposal
# ---------------------------------------------------------

def approve_proposal(
    db: Session,
    proposal_id: str,
    reviewer: UserModel,
    decision_note: str | None = None,
) -> SalesActivityProposalModel:

    _require_active_actor(reviewer)

    # Lock the proposal row to prevent concurrent approvals.
    statement = (
        select(SalesActivityProposalModel)
        .where(
            SalesActivityProposalModel.proposal_id == proposal_id
        )
        .with_for_update()
    )

    proposal = db.scalar(statement)

    if proposal is None:
        raise ProposalNotFoundError(
            "Proposal not found."
        )

    _validate_reviewer_scope(
        db,
        reviewer,
        proposal,
    )

    if proposal.status != "pending":
        raise ProposalConflictError(
            f"Cannot approve a proposal with status '{proposal.status}'."
        )

    # Revalidate the business references at approval time.
    account = db.get(
        AccountModel,
        proposal.account_id,
    )

    owner = db.get(
        UserModel,
        proposal.owner_id,
    )

    if account is None:
        raise ProposalValidationError(
            "The proposal account no longer exists."
        )

    if (
        owner is None
        or not owner.is_active
        or owner.role != "sales_rep"
    ):
        raise ProposalValidationError(
            "The assigned sales representative is no longer active."
        )

    if proposal.opportunity_id is not None:

        opportunity = db.get(
            OpportunityModel,
            proposal.opportunity_id,
        )

        if (
            opportunity is None
            or opportunity.account_id != proposal.account_id
            or opportunity.owner_id != proposal.owner_id
        ):
            raise ProposalValidationError(
                "The proposal opportunity is no longer valid."
            )

    if proposal.contact_id is not None:

        contact = db.get(
            ContactModel,
            proposal.contact_id,
        )

        if (
            contact is None
            or contact.account_id != proposal.account_id
        ):
            raise ProposalValidationError(
                "The proposal contact is no longer valid."
            )

    # Create the real business record.
    activity = SalesActivityModel(
        account_id=proposal.account_id,
        opportunity_id=proposal.opportunity_id,
        contact_id=proposal.contact_id,
        owner_id=proposal.owner_id,
        activity_type=proposal.activity_type,
        subject=proposal.subject,
        notes=proposal.notes,
        activity_status="planned",
        due_at=proposal.due_at,
    )

    db.add(activity)

    try:
        # Obtain the generated activity ID.
        db.flush()

        # Update the proposal in the same transaction.
        proposal.status = "approved"
        proposal.reviewed_by_id = reviewer.user_id
        proposal.reviewed_at = datetime.now(timezone.utc)
        proposal.decision_note = decision_note
        proposal.created_activity_id = activity.activity_id

        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(proposal)

    return proposal


# ---------------------------------------------------------
# Reject proposal
# ---------------------------------------------------------

def reject_proposal(
    db: Session,
    proposal_id: str,
    reviewer: UserModel,
    decision_note: str,
) -> SalesActivityProposalModel:

    _require_active_actor(reviewer)

    if (
        not isinstance(decision_note, str)
        or len(decision_note.strip()) < 3
    ):
        raise ProposalValidationError(
            "A rejection reason of at least 3 characters is required."
        )

    statement = (
        select(SalesActivityProposalModel)
        .where(
            SalesActivityProposalModel.proposal_id == proposal_id
        )
        .with_for_update()
    )

    proposal = db.scalar(statement)

    if proposal is None:
        raise ProposalNotFoundError(
            "Proposal not found."
        )

    _validate_reviewer_scope(
        db,
        reviewer,
        proposal,
    )

    if proposal.status != "pending":
        raise ProposalConflictError(
            f"Cannot reject a proposal with status '{proposal.status}'."
        )

    proposal.status = "rejected"
    proposal.reviewed_by_id = reviewer.user_id
    proposal.reviewed_at = datetime.now(timezone.utc)
    proposal.decision_note = decision_note.strip()

    try:
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(proposal)

    return proposal
