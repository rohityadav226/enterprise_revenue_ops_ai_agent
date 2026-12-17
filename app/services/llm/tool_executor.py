import json

from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.services import (
    account_analytics_service,
    booking_analytics_service,
    pipeline_analytics_service,
    sales_performance_service,
    sales_target_analytics_service,
)

from app.services.booking_analytics_service import BookingFilters
from app.services.account_analytics_service import AccountSummaryFilters
from app.services.revops_query_service import OpportunityFilters
from app.services.sales_performance_service import SalesPerformanceFilters
from app.services.sales_target_analytics_service import QuotaFilters


BUSINESS_TIMEZONE = ZoneInfo("Asia/Kolkata")


# ---------------------------------------------------------
# Shared validation
# ---------------------------------------------------------

class StrictToolArguments(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )


class ScopedToolArguments(StrictToolArguments):

    region: str | None = None
    owner_id: int | None = None

    @field_validator("region")
    @classmethod
    def validate_region(cls, value):

        if value is not None:
            value = value.strip()

            if not value:
                raise ValueError(
                    "Region cannot be blank. Use null instead."
                )

        return value

    @field_validator("owner_id")
    @classmethod
    def validate_owner_id(cls, value):

        if value is not None and value <= 0:
            raise ValueError(
                "owner_id must be positive"
            )

        return value

def validate_date_range(start_date, end_date):

    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise ValueError(
            "start_date cannot be after end_date"
        )


def convert_date_range_to_datetimes(start_date, end_date):
    """
    Convert inclusive calendar dates into timezone-aware
    datetime boundaries.

    Example:
        2026-01-01 through 2026-01-31

    Becomes:
        start_at = 2026-01-01 00:00 Asia/Kolkata
        end_at   = 2026-02-01 00:00 Asia/Kolkata

    The end boundary is exclusive.
    """

    start_at = None
    end_at = None

    if start_date is not None:
        start_at = datetime.combine(
            start_date,
            time.min,
            tzinfo=BUSINESS_TIMEZONE,
        )

    if end_date is not None:
        end_at = datetime.combine(
            end_date + timedelta(days=1),
            time.min,
            tzinfo=BUSINESS_TIMEZONE,
        )

    return start_at, end_at


# ---------------------------------------------------------
# Pipeline arguments
# ---------------------------------------------------------

class PipelineOverviewArguments(StrictToolArguments):

    region: str | None

    @field_validator("region")
    @classmethod
    def validate_region(cls, value):

        if value is not None:
            value = value.strip()

            if not value:
                raise ValueError(
                    "Region cannot be blank. Use null instead."
                )

        return value


# ---------------------------------------------------------
# Booking arguments
# ---------------------------------------------------------

class BookingArguments(ScopedToolArguments):

    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):

        validate_date_range(
            self.start_date,
            self.end_date,
        )

        return self


# ---------------------------------------------------------
# Account arguments
# ---------------------------------------------------------

class AccountSummaryArguments(ScopedToolArguments):

    account_status: str | None = None

    @field_validator("account_status")
    @classmethod
    def validate_account_status(cls, value):

        allowed_statuses = {
            "prospect",
            "customer",
            "churned",
            "inactive",
        }

        if value is not None and value not in allowed_statuses:
            raise ValueError(
                "Invalid account status"
            )

        return value


# ---------------------------------------------------------
# Sales performance arguments
# ---------------------------------------------------------

class SalesPerformanceArguments(ScopedToolArguments):

    start_date: date | None = None
    end_date: date | None = None

    product_ids: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_filters(self):

        validate_date_range(
            self.start_date,
            self.end_date,
        )

        if any(product_id <= 0 for product_id in self.product_ids):
            raise ValueError(
                "All product IDs must be positive"
            )

        return self


# ---------------------------------------------------------
# Sales target arguments
# ---------------------------------------------------------

class SalespersonPerformanceArguments(ScopedToolArguments):

    period_start: date
    period_end: date

    @model_validator(mode="after")
    def validate_period(self):

        if self.period_start > self.period_end:
            raise ValueError(
                "period_start cannot be after period_end"
            )

        return self


# ---------------------------------------------------------
# JSON serialization
# ---------------------------------------------------------

def make_json_safe(value: Any) -> Any:
    """
    Recursively convert analytics results into JSON-safe data.

    Decimal values are converted to strings to avoid
    losing monetary precision.
    """

    if value is None:
        return None

    if isinstance(value, (str, int, bool)):
        return value

    if isinstance(value, float):
        return value

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, BaseModel):
        return make_json_safe(
            value.model_dump(mode="python")
        )

    if is_dataclass(value) and not isinstance(value, type):
        return make_json_safe(asdict(value))

    # SQLAlchemy Row support.
    if hasattr(value, "_mapping"):
        return make_json_safe(dict(value._mapping))

    if isinstance(value, Mapping):
        return {
            str(key): make_json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            make_json_safe(item)
            for item in value
        ]

    if isinstance(value, set):
        return [
            make_json_safe(item)
            for item in value
        ]

    raise TypeError(
        f"Unsupported result type: {type(value).__name__}"
    )


# ---------------------------------------------------------
# Tool argument parsing
# ---------------------------------------------------------

def parse_tool_arguments(arguments: str | dict) -> dict:

    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)

        except json.JSONDecodeError as exc:
            raise ValueError(
                "Tool arguments contain invalid JSON."
            ) from exc

    if not isinstance(arguments, dict):
        raise ValueError(
            "Tool arguments must be a JSON object."
        )

    return arguments


# ---------------------------------------------------------
# Main allowlisted tool executor
# ---------------------------------------------------------

def execute_revops_tool(
    db: Session,
    tool_name: str,
    arguments: str | dict,
) -> Any:

    arguments = parse_tool_arguments(arguments)

    # 1. Pipeline overview
    if tool_name == "get_pipeline_overview":

        validated_args = PipelineOverviewArguments.model_validate(
            arguments
        )

        filters = OpportunityFilters(
            region=validated_args.region
        )

        result = pipeline_analytics_service.get_pipeline_overview(
            db=db,
            filters=filters,
        )

    # 1.1. Pipeline stage distribution
    elif tool_name == "get_pipeline_stage_distribution":

        validated_args = PipelineOverviewArguments.model_validate(
            arguments
        )

        filters = OpportunityFilters(
            region=validated_args.region
        )

        result = (
            pipeline_analytics_service.get_pipeline_stage_distribution(
                db=db,
                filters=filters,
            )
        )

    # 2. Actual bookings grouped by month
    elif tool_name == "get_bookings_by_month":

        validated_args = BookingArguments.model_validate(
            arguments
        )

        start_at, end_at = convert_date_range_to_datetimes(
            validated_args.start_date,
            validated_args.end_date,
        )

        filters = BookingFilters(
            start_at=start_at,
            end_at=end_at,
            region=validated_args.region,
            owner_id=validated_args.owner_id,
        )

        result = booking_analytics_service.get_bookings_by_month(
            db=db,
            filters=filters,
        )

    # 3. Account summaries
    elif tool_name == "get_account_summaries":

        validated_args = AccountSummaryArguments.model_validate(
            arguments
        )

        filters = AccountSummaryFilters(
            region=validated_args.region,
            owner_id=validated_args.owner_id,
            account_status=validated_args.account_status,
        )

        result = account_analytics_service.get_account_summaries(
            db=db,
            filters=filters,
        )

    # 4. Salesperson win-rate analytics
    elif tool_name == "get_win_rate_by_owner":

        validated_args = SalesPerformanceArguments.model_validate(
            arguments
        )

        start_at, end_at = convert_date_range_to_datetimes(
            validated_args.start_date,
            validated_args.end_date,
        )

        filters = SalesPerformanceFilters(
            start_at=start_at,
            end_at=end_at,
            region=validated_args.region,
            owner_id=validated_args.owner_id,
            product_ids=tuple(validated_args.product_ids),
        )

        result = sales_performance_service.get_win_rate_by_owner(
            db=db,
            filters=filters,
        )

    # 5. Salesperson quota and booking performance
    elif tool_name == "get_salesperson_performance":

        validated_args = SalespersonPerformanceArguments.model_validate(
            arguments
        )

        filters = QuotaFilters(
            period_start=validated_args.period_start,
            period_end=validated_args.period_end,
            region=validated_args.region,
            owner_id=validated_args.owner_id,
        )

        result = sales_target_analytics_service.get_salesperson_performance(
            db=db,
            filters=filters,
        )

    else:
        raise ValueError(
            f"Unknown tool: {tool_name}"
        )

    return make_json_safe(result)