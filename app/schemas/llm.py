from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
    field_validator,
)

class RevOpsQuestion(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    intent: Literal[
        "opportunity_pipeline",
        "bookings",
        "pipeline_health",
        "sales_performance",
        "quota_attainment",
        "account_summary",
        "unknown",
    ] = Field(
        description="The RevOps capability needed to answer the question."
    )

    region: str | None = Field(
        description="Explicitly requested sales region, otherwise null."
    )

    salesperson: str | None = Field(
        description="Explicitly named salesperson, otherwise null."
    )

    product: str | None = Field(
        description="Explicitly named product, otherwise null."
    )

    account: str | None = Field(
        description="Explicitly named customer account, otherwise null."
    )

    period_start: date | None = Field(
        description="Explicit start date in YYYY-MM-DD format, otherwise null."
    )

    period_end: date | None = Field(
        description="Explicit end date in YYYY-MM-DD format, otherwise null."
    )

    period_expression: str | None = Field(
        description="Original relative period phrase, such as last quarter, otherwise null."
    )

    group_by: Literal[
        "month",
        "region",
        "product",
        "salesperson",
        "stage",
        "none",
    ] = Field(
        description="Requested aggregation or grouping."
    )

    needs_clarification: bool = Field(
        description="Whether the question needs clarification before execution."
    )

    clarification_question: str | None = Field(
        description="A specific clarification question, otherwise null."
    )

    @model_validator(mode="after")
    def validate_period(self):

        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_start > self.period_end
        ):
            raise ValueError(
                "period_start cannot be later than period_end."
            )

        if (
            self.needs_clarification
            and not self.clarification_question
        ):
            raise ValueError(
                "A clarification question is required when clarification is needed."
            )

        return self

class ContextualizedQuestion(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    standalone_question: str = Field(
        min_length=1,
        max_length=2000,
    )

    is_follow_up: bool

class AnalyticsFilterExtraction(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    region: str | None = None

    start_date: date | None = None
    end_date: date | None = None

    period_start: date | None = None
    period_end: date | None = None

    account_status: Literal[
        "prospect",
        "customer",
        "churned",
        "inactive",
    ] | None = None

    salesperson: str | None = None
    product: str | None = None

    @field_validator("region", "salesperson", "product")
    @classmethod
    def normalize_optional_text(cls, value):

        if value is None:
            return None

        value = value.strip()

        return value or None

    @model_validator(mode="after")
    def validate_date_ranges(self):

        if (
            self.start_date is not None
            and self.end_date is not None
            and self.start_date > self.end_date
        ):
            raise ValueError(
                "start_date cannot be after end_date."
            )

        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_start > self.period_end
        ):
            raise ValueError(
                "period_start cannot be after period_end."
            )

        return self