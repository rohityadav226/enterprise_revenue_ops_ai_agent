from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re


def _decimal(value) -> Decimal:
    if value is None:
        return Decimal("0")

    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid analytics number: {value}") from exc

    if not number.is_finite():
        raise ValueError(f"Non-finite analytics number: {value}")

    return number


def _number(value) -> str:
    return f"{_decimal(value):,.2f}".rstrip("0").rstrip(".")


def _money(value, currency_code=None) -> str:
    amount = _number(value)
    return f"{currency_code} {amount}" if currency_code else amount


def _month_label(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%b %Y")

    raw = str(value or "")

    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsed.strftime("%b %Y")
    except ValueError:
        return raw or "Unknown period"


def _is_lowest_question(question: str) -> bool:
    return bool(
        re.search(
            r"\b(lowest|smallest|least|minimum|min)\b",
            question,
            re.IGNORECASE,
        )
    )


def build_pipeline_overview_answer(result: dict) -> str:
    if not isinstance(result, dict):
        return "The pipeline analytics result had an unexpected format."

    count = result.get("open_opportunity_count", 0)

    return (
        f"The open pipeline contains {count} opportunities. "
        f"Open pipeline value: {_number(result.get('open_pipeline'))}. "
        f"Weighted pipeline: {_number(result.get('weighted_pipeline'))}. "
        f"Average opportunity value: "
        f"{_number(result.get('average_opportunity_value'))}. "
        f"Weighted pipeline probability: "
        f"{_number(result.get('weighted_probability_pct'))}%."
    )


def build_pipeline_stage_answer(
    question: str,
    analytics_result: list[dict],
) -> str:
    if not analytics_result:
        return "No open pipeline opportunities were found for the requested filters."

    metric = (
        "weighted_pipeline"
        if re.search(r"\bweighted\b", question, re.IGNORECASE)
        else "pipeline_value"
    )
    metric_label = (
        "weighted pipeline"
        if metric == "weighted_pipeline"
        else "pipeline value"
    )

    is_comparison = bool(
        re.search(
            r"\b(which|highest|lowest|largest|smallest|greatest|"
            r"most|least|top|maximum|max|minimum|min)\b",
            question,
            re.IGNORECASE,
        )
    )

    if is_comparison:
        lowest = _is_lowest_question(question)

        ranked = sorted(
            analytics_result,
            key=lambda row: _decimal(row.get(metric)),
            reverse=not lowest,
        )

        selected_value = _decimal(ranked[0].get(metric))
        selected_label = "lowest" if lowest else "highest"

        tied = [
            row
            for row in ranked
            if _decimal(row.get(metric)) == selected_value
        ]

        if len(tied) > 1:
            names = ", ".join(
                row["stage"].replace("_", " ").title()
                for row in tied
            )
            return (
                f"{names} are tied for the {selected_label} "
                f"{metric_label}, at {_number(selected_value)}."
            )

        selected = ranked[0]["stage"].replace("_", " ").title()

        answer = (
            f"{selected} has the {selected_label} {metric_label}, "
            f"at {_number(selected_value)}."
        )

        if len(ranked) > 1:
            second_value = _decimal(ranked[1].get(metric))
            second_name = ranked[1]["stage"].replace("_", " ").title()
            difference = abs(selected_value - second_value)
            direction = "lower" if lowest else "higher"

            answer += (
                f" This is {_number(difference)} {direction} than "
                f"{second_name} ({_number(second_value)})."
            )

        return answer

    summaries = []

    for row in analytics_result:
        stage = row["stage"].replace("_", " ").title()
        count = row.get("opportunity_count", 0)
        noun = "opportunity" if count == 1 else "opportunities"

        summaries.append(
            f"{stage}: {count} {noun}, "
            f"pipeline value {_number(row.get('pipeline_value'))}, "
            f"weighted pipeline {_number(row.get('weighted_pipeline'))}, "
            f"{_number(row.get('pipeline_value_pct'))}% of total pipeline"
        )

    return "Pipeline breakdown by stage: " + "; ".join(summaries) + "."


def build_bookings_answer(result: list[dict]) -> str:
    if not result:
        return "No bookings matched the requested reporting period and filters."

    grouped = defaultdict(list)

    for row in result:
        grouped[row.get("currency_code") or "Unspecified currency"].append(row)

    sections = []

    for currency, rows in sorted(grouped.items()):
        rows = sorted(rows, key=lambda row: str(row.get("month", "")))

        total_count = sum(int(row.get("booking_count") or 0) for row in rows)
        total_value = sum(
            (_decimal(row.get("total_bookings")) for row in rows),
            Decimal("0"),
        )

        weighted_average_numerator = sum(
            (
                _decimal(row.get("average_booking_size"))
                * int(row.get("booking_count") or 0)
                for row in rows
            ),
            Decimal("0"),
        )

        average_size = (
            weighted_average_numerator / total_count
            if total_count
            else Decimal("0")
        )

        monthly = [
            (
                f"{_month_label(row.get('month'))}: "
                f"{row.get('booking_count', 0)} bookings, "
                f"{_money(row.get('total_bookings'), currency)}"
            )
            for row in rows
        ]

        sections.append(
            f"{currency}: {total_count} bookings totalling "
            f"{_money(total_value, currency)}. "
            f"Average booking size: {_money(average_size, currency)}. "
            f"Monthly results: " + "; ".join(monthly) + "."
        )

    return "Booking performance. " + " ".join(sections)


def build_account_answer(result: list[dict]) -> str:
    if not result:
        return "No accounts matched the requested filters."

    account_ids = {
        row.get("account_id")
        for row in result
        if row.get("account_id") is not None
    }

    grouped = defaultdict(list)

    for row in result:
        grouped[row.get("currency_code") or "No financial currency"].append(row)

    sections = [
        f"Found {len(account_ids)} accounts."
    ]

    for currency, rows in sorted(grouped.items()):
        rows = sorted(
            rows,
            key=lambda row: _decimal(row.get("open_pipeline")),
            reverse=True,
        )

        account_lines = []

        for row in rows[:8]:
            name = row.get("company_name") or "Unnamed account"
            status = row.get("account_status") or "unknown status"

            line = (
                f"{name} ({status}): "
                f"{row.get('open_opportunity_count', 0)} open opportunities, "
                f"{row.get('contact_count', 0)} contacts, "
                f"{row.get('completed_activity_count', 0)} completed activities"
            )

            if currency != "No financial currency":
                line += (
                    f", open pipeline {_money(row.get('open_pipeline'), currency)}, "
                    f"bookings {_money(row.get('total_bookings'), currency)}"
                )

            account_lines.append(line + ".")

        if len(rows) > 8:
            account_lines.append(f"{len(rows) - 8} additional accounts omitted.")

        sections.append(f"{currency}: " + " ".join(account_lines))

    return "Account summary. " + " ".join(sections)


def build_win_rate_answer(
    question: str,
    result: list[dict],
) -> str:
    if not result:
        return "No closed opportunities matched the requested filters."

    lowest = _is_lowest_question(question)

    ranked = sorted(
        result,
        key=lambda row: _decimal(row.get("win_rate_pct")),
        reverse=not lowest,
    )

    lines = []

    for row in ranked[:10]:
        name = row.get("owner_name") or f"Salesperson {row.get('owner_id')}"
        won = row.get("closed_won", 0)
        lost = row.get("closed_lost", 0)
        total = row.get("total_closed", 0)

        lines.append(
            f"{name}: {won} wins from {total} closed opportunities "
            f"({lost} losses), win rate {_number(row.get('win_rate_pct'))}%."
        )

    if len(ranked) > 10:
        lines.append(f"{len(ranked) - 10} additional salespeople omitted.")

    return "Sales win rate by representative. " + " ".join(lines)


def build_quota_answer(
    question: str,
    result: list[dict],
) -> str:
    if not result:
        return (
            "No salesperson quota targets matched the requested reporting "
            "period and filters. The dates must match a configured target period."
        )

    grouped = defaultdict(list)

    for row in result:
        grouped[row.get("currency_code") or "Unknown currency"].append(row)

    asks_below_quota = bool(
        re.search(
            r"\b(below|under|missed|short of|not meeting)\b",
            question,
            re.IGNORECASE,
        )
    )

    sections = []

    for currency, rows in sorted(grouped.items()):
        target_total = sum(
            (_decimal(row.get("target_amount")) for row in rows),
            Decimal("0"),
        )
        actual_total = sum(
            (_decimal(row.get("actual_bookings")) for row in rows),
            Decimal("0"),
        )

        attainment = (
            actual_total * Decimal("100") / target_total
            if target_total
            else Decimal("0")
        )

        ranked = sorted(
            rows,
            key=lambda row: _decimal(row.get("quota_attainment_pct")),
            reverse=True,
        )

        if asks_below_quota:
            ranked = [
                row for row in ranked
                if _decimal(row.get("quota_attainment_pct")) < 100
            ]

        period_start = rows[0].get("period_start")
        period_end = rows[0].get("period_end")

        period_label = (
            f"Reporting period {period_start} to {period_end}. "
            if period_start and period_end
            else ""
        )

        if asks_below_quota and not ranked:
            sections.append(
                f"{currency}: all representatives with configured targets "
                f"met or exceeded quota."
            )
            continue

        if not ranked:
            sections.append(f"{currency}: no matching representatives.")
            continue

        rep_lines = []

        for row in ranked[:10]:
            name = row.get("owner_name") or f"Salesperson {row.get('user_id')}"
            actual = _decimal(row.get("actual_bookings"))
            target = _decimal(row.get("target_amount"))
            rate = _decimal(row.get("quota_attainment_pct"))

            line = (
                f"{name}: {_money(actual, currency)} actual against "
                f"{_money(target, currency)} target "
                f"({ _number(rate) }% attainment)"
            )

            remaining = _decimal(row.get("remaining_to_target"))
            over_target = _decimal(row.get("over_target_amount"))

            if remaining > 0:
                line += f", {_money(remaining, currency)} remaining"
            elif over_target > 0:
                line += f", {_money(over_target, currency)} above target"

            rep_lines.append(line + ".")

        sections.append(
            f"{currency}. {period_label}"
            f"Team attainment: {_number(attainment)}% "
            f"({_money(actual_total, currency)} actual against "
            f"{_money(target_total, currency)} target). "
            + " ".join(rep_lines)
        )

    return "Quota performance. " + " ".join(sections)


def build_analytics_answer(
    question: str,
    tool_name: str,
    analytics_result,
) -> str:
    expected_result_type = (
        dict
        if tool_name == "get_pipeline_overview"
        else list
    )

    if not isinstance(analytics_result, expected_result_type):
        return (
            f"The analytics tool '{tool_name}' executed, "
            "but returned an unexpected result format."
        )

    if isinstance(analytics_result, list):
        if not all(isinstance(row, dict) for row in analytics_result):
            return (
                f"The analytics tool '{tool_name}' returned "
                "invalid result records."
            )
        
    builders = {
        "get_pipeline_overview": (
            lambda result: build_pipeline_overview_answer(result)
        ),
        "get_pipeline_stage_distribution": (
            lambda result: build_pipeline_stage_answer(question, result)
        ),
        "get_bookings_by_month": build_bookings_answer,
        "get_account_summaries": build_account_answer,
        "get_win_rate_by_owner": (
            lambda result: build_win_rate_answer(question, result)
        ),
        "get_salesperson_performance": (
            lambda result: build_quota_answer(question, result)
        ),
    }

    builder = builders.get(tool_name)

    if builder is None:
        return "The analytics operation completed, but no answer formatter is configured."

    return builder(analytics_result)