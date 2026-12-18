
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from pydantic import ValidationError

from app.schemas.proposals import (
    SalesActivityProposalCreate,
    SalesActivityProposalRead,
    SalesActivityProposalApproval,
    SalesActivityProposalRejection,
    ProposalGenerationRequest,
    SalesActivityProposalDraft
)


def valid_proposal_payload():

    return {
        "account_id": 1,
        "opportunity_id": 10,
        "contact_id": 5,
        "owner_id": 2,
        "activity_type": "call",
        "subject": "Follow up on proposal",
        "notes": "Discuss pricing and timeline.",
        "due_at": datetime(
            2027, 1, 15, 10, 0,
            tzinfo=timezone.utc,
        ),
    }


def test_valid_proposal_creation():

    proposal = SalesActivityProposalCreate.model_validate(
        valid_proposal_payload()
    )

    assert proposal.account_id == 1
    assert proposal.owner_id == 2
    assert proposal.activity_type == "call"


def test_subject_is_trimmed():

    payload = valid_proposal_payload()
    payload["subject"] = "  Follow up  "

    proposal = SalesActivityProposalCreate.model_validate(
        payload
    )

    assert proposal.subject == "Follow up"


def test_blank_subject_is_rejected():

    payload = valid_proposal_payload()
    payload["subject"] = "   "

    with pytest.raises(ValidationError):
        SalesActivityProposalCreate.model_validate(payload)


def test_invalid_activity_type_is_rejected():

    payload = valid_proposal_payload()
    payload["activity_type"] = "whatsapp"

    with pytest.raises(ValidationError):
        SalesActivityProposalCreate.model_validate(payload)


def test_non_positive_account_id_is_rejected():

    payload = valid_proposal_payload()
    payload["account_id"] = 0

    with pytest.raises(ValidationError):
        SalesActivityProposalCreate.model_validate(payload)


def test_naive_due_date_is_rejected():

    payload = valid_proposal_payload()
    payload["due_at"] = datetime(2027, 1, 15, 10, 0)

    with pytest.raises(ValidationError):
        SalesActivityProposalCreate.model_validate(payload)


def test_client_cannot_set_proposal_status():

    payload = valid_proposal_payload()
    payload["status"] = "approved"

    with pytest.raises(ValidationError):
        SalesActivityProposalCreate.model_validate(payload)


def test_client_cannot_set_proposer_identity():

    payload = valid_proposal_payload()
    payload["proposed_by_id"] = 99

    with pytest.raises(ValidationError):
        SalesActivityProposalCreate.model_validate(payload)


def test_approval_note_is_optional():

    approval = SalesActivityProposalApproval()

    assert approval.decision_note is None


def test_rejection_requires_reason():

    with pytest.raises(ValidationError):
        SalesActivityProposalRejection(
            decision_note=" "
        )


def test_rejection_reason_is_trimmed():

    rejection = SalesActivityProposalRejection(
        decision_note="  Not relevant  "
    )

    assert rejection.decision_note == "Not relevant"


def test_proposal_read_from_attributes():

    now = datetime.now(timezone.utc)

    db_record = SimpleNamespace(
        proposal_id="proposal-123",
        account_id=1,
        opportunity_id=10,
        contact_id=5,
        owner_id=2,
        proposed_by_id=3,
        reviewed_by_id=None,
        activity_type="call",
        subject="Follow up",
        notes=None,
        due_at=now,
        status="pending",
        decision_note=None,
        reviewed_at=None,
        created_activity_id=None,
        created_at=now,
    )

    response = SalesActivityProposalRead.model_validate(
        db_record
    )

    assert response.proposal_id == "proposal-123"
    assert response.status == "pending"
    assert response.created_activity_id is None

def test_valid_proposal_generation_request():

    request = ProposalGenerationRequest(
        instruction="Prepare a follow-up call.",
        account_id=1,
        owner_id=2,
        opportunity_id=10,
    )

    assert request.account_id == 1
    assert request.owner_id == 2


def test_generation_request_rejects_invalid_account_id():

    with pytest.raises(ValidationError):

        ProposalGenerationRequest(
            instruction="Prepare a follow-up call.",
            account_id=0,
            owner_id=2,
        )


def test_valid_structured_proposal_draft():

    draft = SalesActivityProposalDraft(
        activity_type="call",
        subject="Discuss CRM implementation",
        notes="Review deployment timeline.",
        due_at=datetime.fromisoformat(
            "2027-01-15T10:00:00+05:30"
        ),
    )

    assert draft.activity_type == "call"
    assert draft.subject == "Discuss CRM implementation"


def test_draft_rejects_unapproved_fields():

    with pytest.raises(ValidationError):

        SalesActivityProposalDraft(
            activity_type="call",
            subject="Follow up",
            notes=None,
            due_at=None,
            status="approved",
        )
