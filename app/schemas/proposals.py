
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


ActivityType = Literal[
    "call",
    "email",
    "meeting",
    "demo",
    "task",
]

ProposalStatus = Literal[
    "pending",
    "approved",
    "rejected",
]

class ProposalGenerationResponse(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    message: str

    proposal: SalesActivityProposalRead

    execution_steps: list[str]

class SalesActivityProposalCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    account_id: int = Field(gt=0)

    opportunity_id: int | None = Field(
        default=None,
        gt=0,
    )

    contact_id: int | None = Field(
        default=None,
        gt=0,
    )

    owner_id: int = Field(gt=0)

    activity_type: ActivityType

    subject: str = Field(
        min_length=1,
        max_length=150,
    )

    notes: str | None = Field(
        default=None,
        max_length=5000,
    )

    due_at: datetime | None = None

    @field_validator("subject", mode="before")
    @classmethod
    def validate_subject(cls, value):

        if isinstance(value, str):
            value = value.strip()

        return value

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value):

        if value is None:
            return None

        if isinstance(value, str):
            value = value.strip()

        return value or None

    @field_validator("due_at")
    @classmethod
    def validate_due_at_timezone(cls, value):

        if value is not None:
            if (
                value.tzinfo is None
                or value.utcoffset() is None
            ):
                raise ValueError(
                    "due_at must include timezone information."
                )

        return value


class SalesActivityProposalRead(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    proposal_id: str

    account_id: int
    opportunity_id: int | None
    contact_id: int | None
    owner_id: int

    proposed_by_id: int
    reviewed_by_id: int | None

    activity_type: ActivityType
    subject: str
    notes: str | None
    due_at: datetime | None

    status: ProposalStatus

    decision_note: str | None
    reviewed_at: datetime | None

    created_activity_id: int | None

    created_at: datetime


class SalesActivityProposalApproval(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    decision_note: str | None = Field(
        default=None,
        max_length=1000,
    )

    @field_validator("decision_note", mode="before")
    @classmethod
    def normalize_decision_note(cls, value):

        if value is None:
            return None

        if isinstance(value, str):
            value = value.strip()

        return value or None


class SalesActivityProposalRejection(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    decision_note: str = Field(
        min_length=3,
        max_length=1000,
    )

    @field_validator("decision_note", mode="before")
    @classmethod
    def validate_decision_note(cls, value):

        if not isinstance(value, str):
            raise ValueError(
                "A rejection reason is required."
            )

        value = value.strip()

        if len(value) < 3:
            raise ValueError(
                "Rejection reason must contain at least 3 characters."
            )

        return value


class ProposalGenerationRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    instruction: str = Field(
        min_length=5,
        max_length=2000,
    )

    account_id: int = Field(gt=0)

    owner_id: int = Field(gt=0)

    opportunity_id: int | None = Field(
        default=None,
        gt=0,
    )

    contact_id: int | None = Field(
        default=None,
        gt=0,
    )


class SalesActivityProposalDraft(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    activity_type: ActivityType

    subject: str = Field(
        min_length=1,
        max_length=150,
    )

    notes: str | None = Field(
        description="Proposed activity notes, or null if unnecessary."
    )

    due_at: datetime | None = Field(
        description=(
            "Proposed timezone-aware due date and time. "
            "Use null when the user has not provided enough "
            "information to determine a due date."
        )
    )

    @field_validator("subject", mode="before")
    @classmethod
    def normalize_subject(cls, value):

        if isinstance(value, str):
            value = value.strip()

        return value

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value):

        if value is None:
            return None

        if isinstance(value, str):
            value = value.strip()

        return value or None

    @field_validator("due_at")
    @classmethod
    def validate_due_at_timezone(cls, value):

        if value is not None and (
            value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise ValueError(
                "due_at must include timezone information."
            )

        return value
