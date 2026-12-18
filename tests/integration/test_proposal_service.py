
from datetime import datetime, timezone

import pytest

from sqlalchemy import func, select

from app.models import (
    UserModel,
    SalesActivityModel,
    SalesActivityProposalModel,
)

from app.schemas.proposals import SalesActivityProposalCreate

from app.services.proposal_service import (
    create_proposal,
    approve_proposal,
    reject_proposal,
    ProposalConflictError,
    ProposalPermissionError,
)


def create_test_manager(db, manager_id_suffix="1"):

    manager = UserModel(
        username=f"test_manager_{manager_id_suffix}",
        hashed_password="test-hash",
        full_name="Test Sales Manager",
        role="sales_manager",
        is_active=True,
    )

    db.add(manager)
    db.flush()

    return manager


def make_proposal_payload(scenario):

    return SalesActivityProposalCreate(
        account_id=scenario["northstar"].account_id,
        opportunity_id=scenario["open_riya"].opportunity_id,
        owner_id=scenario["riya"].user_id,
        activity_type="call",
        subject="Follow up on CRM proposal",
        notes="Discuss pricing and implementation timeline.",
        due_at=datetime(
            2027, 1, 15, 10, 0,
            tzinfo=timezone.utc,
        ),
    )


def count_sales_activities(db):

    return db.scalar(
        select(func.count()).select_from(SalesActivityModel)
    )


def test_create_proposal_does_not_create_sales_activity(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario
    riya = scenario["riya"]

    before_count = count_sales_activities(db)

    proposal = create_proposal(
        db=db,
        proposal_data=make_proposal_payload(scenario),
        actor=riya,
    )

    after_count = count_sales_activities(db)

    assert proposal.status == "pending"
    assert proposal.proposed_by_id == riya.user_id
    assert proposal.created_activity_id is None

    assert before_count == after_count


def test_manager_can_approve_proposal(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario

    riya = scenario["riya"]

    manager = create_test_manager(db)

    riya.manager_id = manager.user_id
    db.flush()

    proposal = create_proposal(
        db=db,
        proposal_data=make_proposal_payload(scenario),
        actor=riya,
    )

    approved = approve_proposal(
        db=db,
        proposal_id=proposal.proposal_id,
        reviewer=manager,
        decision_note="Approved after reviewing the opportunity.",
    )

    assert approved.status == "approved"
    assert approved.reviewed_by_id == manager.user_id
    assert approved.created_activity_id is not None

    activity = db.get(
        SalesActivityModel,
        approved.created_activity_id,
    )

    assert activity is not None
    assert activity.account_id == proposal.account_id
    assert activity.opportunity_id == proposal.opportunity_id
    assert activity.owner_id == proposal.owner_id
    assert activity.activity_type == "call"
    assert activity.activity_status == "planned"


def test_proposal_cannot_be_approved_twice(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario

    riya = scenario["riya"]

    manager = create_test_manager(db)

    riya.manager_id = manager.user_id
    db.flush()

    proposal = create_proposal(
        db=db,
        proposal_data=make_proposal_payload(scenario),
        actor=riya,
    )

    approve_proposal(
        db=db,
        proposal_id=proposal.proposal_id,
        reviewer=manager,
    )

    with pytest.raises(ProposalConflictError):

        approve_proposal(
            db=db,
            proposal_id=proposal.proposal_id,
            reviewer=manager,
        )


def test_manager_can_reject_proposal(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario

    riya = scenario["riya"]

    manager = create_test_manager(db)

    riya.manager_id = manager.user_id
    db.flush()

    before_count = count_sales_activities(db)

    proposal = create_proposal(
        db=db,
        proposal_data=make_proposal_payload(scenario),
        actor=riya,
    )

    rejected = reject_proposal(
        db=db,
        proposal_id=proposal.proposal_id,
        reviewer=manager,
        decision_note="The opportunity is already being handled.",
    )

    after_count = count_sales_activities(db)

    assert rejected.status == "rejected"
    assert rejected.reviewed_by_id == manager.user_id
    assert rejected.created_activity_id is None

    assert before_count == after_count


def test_proposer_cannot_approve_own_proposal(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario

    riya = scenario["riya"]

    proposal = create_proposal(
        db=db,
        proposal_data=make_proposal_payload(scenario),
        actor=riya,
    )

    with pytest.raises(ProposalPermissionError):

        approve_proposal(
            db=db,
            proposal_id=proposal.proposal_id,
            reviewer=riya,
        )


def test_unrelated_manager_cannot_approve_proposal(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario

    riya = scenario["riya"]

    manager = create_test_manager(db)

    proposal = create_proposal(
        db=db,
        proposal_data=make_proposal_payload(scenario),
        actor=riya,
    )

    with pytest.raises(ProposalPermissionError):

        approve_proposal(
            db=db,
            proposal_id=proposal.proposal_id,
            reviewer=manager,
        )
