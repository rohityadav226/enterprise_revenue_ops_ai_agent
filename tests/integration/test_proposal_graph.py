from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from sqlalchemy import func, select

from app.models import (
    SalesActivityModel,
    SalesActivityProposalModel,
    UserModel
)

from app.schemas.proposals import (
    ProposalGenerationRequest,
    SalesActivityProposalDraft,
)

from app.agents.graphs.proposal_graph import (
    build_proposal_graph,
    create_proposal_initial_state,
)


class FakeProposalProvider:

    def __init__(self):

        self.output_model = None
        self.prompt = None

    async def generate_structured(
        self,
        prompt,
        output_model,
        instructions=None,
    ):

        self.output_model = output_model
        self.prompt = prompt

        return SimpleNamespace(
            data=SalesActivityProposalDraft(
                activity_type="call",
                subject="Follow up on CRM proposal",
                notes="Discuss pricing and implementation timeline.",
                due_at=datetime(
                    2027,
                    1,
                    15,
                    10,
                    0,
                    tzinfo=timezone.utc,
                ),
            )
        )


@pytest.mark.asyncio
async def test_proposal_graph_creates_pending_proposal_only(
    pg_session,
    revenue_scenario,
):

    db = pg_session
    scenario = revenue_scenario

    actor = UserModel(
        username="proposal_graph_analyst",
        hashed_password="test-hash",
        full_name="Proposal Graph Analyst",
        role="revops_analyst",
        is_active=True,
    )

    db.add(actor)
    db.flush()

    provider = FakeProposalProvider()

    payload = ProposalGenerationRequest(
        instruction=(
            "Prepare a call to discuss CRM pricing "
            "and implementation timeline. Schedule "
            "it for January 15, 2027 at 10 AM India time."
        ),
        account_id=scenario["northstar"].account_id,
        opportunity_id=scenario["open_riya"].opportunity_id,
        owner_id=scenario["riya"].user_id,
    )

    before_activities = db.scalar(
        select(func.count()).select_from(
            SalesActivityModel
        )
    )

    graph = build_proposal_graph(
        db=db,
        provider=provider,
        actor=actor,
    )

    result = await graph.ainvoke(
        create_proposal_initial_state(payload)
    )

    proposal = db.get(
        SalesActivityProposalModel,
        result["proposal_id"],
    )

    after_activities = db.scalar(
        select(func.count()).select_from(
            SalesActivityModel
        )
    )

    assert provider.output_model is SalesActivityProposalDraft

    assert proposal is not None
    assert proposal.status == "pending"
    assert proposal.created_activity_id is None

    assert before_activities == after_activities

    assert result["proposal_status"] == "pending"

    assert result["execution_steps"] == [
        "load_proposal_context",
        "generate_proposal_draft",
        "persist_pending_proposal",
    ]
