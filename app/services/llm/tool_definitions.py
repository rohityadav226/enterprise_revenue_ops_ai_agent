GET_PIPELINE_OVERVIEW_TOOL = {
    "type": "function",
    "name": "get_pipeline_overview",
    "description": (
        "Retrieve the open sales pipeline overview. "
        "Use this for open pipeline, weighted pipeline, "
        "average opportunity value, weighted probability, "
        "or pipeline totals. Optionally filter by region. "
        "Do not use this function for actual bookings."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "region": {
                "type": ["string", "null"],
                "description": (
                    "Sales region, such as North or South. "
                    "Use null when no region is specified."
                ),
            }
        },
        "required": ["region"],
        "additionalProperties": False,
    },
    "strict": True,
}


GET_BOOKINGS_BY_MONTH_TOOL = {
    "type": "function",
    "name": "get_bookings_by_month",
    "description": (
        "Retrieve actual signed bookings grouped by month. "
        "Use this for booked contract values and booking trends. "
        "Bookings are not the same as recognized accounting revenue. "
        "Dates are inclusive calendar dates in Asia/Kolkata."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "start_date": {
                "type": ["string", "null"],
                "description": "Start date in YYYY-MM-DD format.",
            },
            "end_date": {
                "type": ["string", "null"],
                "description": "Inclusive end date in YYYY-MM-DD format.",
            },
            "region": {
                "type": ["string", "null"],
                "description": "Optional sales region.",
            },
            "owner_id": {
                "type": ["integer", "null"],
                "description": "Optional opportunity owner ID.",
            },
        },
        "required": [
            "start_date",
            "end_date",
            "region",
            "owner_id",
        ],
        "additionalProperties": False,
    },
    "strict": True,
}


GET_ACCOUNT_SUMMARIES_TOOL = {
    "type": "function",
    "name": "get_account_summaries",
    "description": (
        "Retrieve account summaries, including account-level "
        "opportunity, activity, booking, and contact metrics. "
        "Optionally filter by region, account owner, or account status."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "region": {
                "type": ["string", "null"],
                "description": "Optional sales region.",
            },
            "owner_id": {
                "type": ["integer", "null"],
                "description": "Optional account owner ID.",
            },
            "account_status": {
                "type": ["string", "null"],
                "enum": [
                    "prospect",
                    "customer",
                    "churned",
                    "inactive",
                    None,
                ],
                "description": "Optional account status.",
            },
        },
        "required": [
            "region",
            "owner_id",
            "account_status",
        ],
        "additionalProperties": False,
    },
    "strict": True,
}


GET_WIN_RATE_BY_OWNER_TOOL = {
    "type": "function",
    "name": "get_win_rate_by_owner",
    "description": (
        "Retrieve sales win-rate metrics grouped by salesperson. "
        "Use this for salesperson win rates and sales performance "
        "comparisons. Optionally filter by date range, region, "
        "owner, and product."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "start_date": {
                "type": ["string", "null"],
                "description": "Start date in YYYY-MM-DD format.",
            },
            "end_date": {
                "type": ["string", "null"],
                "description": "Inclusive end date in YYYY-MM-DD format.",
            },
            "region": {
                "type": ["string", "null"],
                "description": "Optional sales region.",
            },
            "owner_id": {
                "type": ["integer", "null"],
                "description": "Optional salesperson owner ID.",
            },
            "product_ids": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "Optional product IDs.",
            },
        },
        "required": [
            "start_date",
            "end_date",
            "region",
            "owner_id",
            "product_ids",
        ],
        "additionalProperties": False,
    },
    "strict": True,
}


GET_SALESPERSON_PERFORMANCE_TOOL = {
    "type": "function",
    "name": "get_salesperson_performance",
    "description": (
        "Retrieve salesperson quota and booking performance "
        "for an exact target reporting period. Use this for "
        "quota attainment, actual bookings versus targets, "
        "and salesperson performance against quota. "
        "The reporting period must match the stored target period."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "period_start": {
                "type": "string",
                "description": "Target period start date in YYYY-MM-DD format.",
            },
            "period_end": {
                "type": "string",
                "description": "Target period end date in YYYY-MM-DD format.",
            },
            "region": {
                "type": ["string", "null"],
                "description": "Optional sales region.",
            },
            "owner_id": {
                "type": ["integer", "null"],
                "description": "Optional salesperson owner ID.",
            },
        },
        "required": [
            "period_start",
            "period_end",
            "region",
            "owner_id",
        ],
        "additionalProperties": False,
    },
    "strict": True,
}

GET_PIPELINE_STAGE_DISTRIBUTION_TOOL = {
    "type": "function",
    "name": "get_pipeline_stage_distribution",
    "description": (
        "Retrieve open pipeline metrics grouped by sales opportunity stage. "
        "Use this when the user asks to break down the pipeline by stage, "
        "compare pipeline values across stages, or see opportunity "
        "distribution by stage. Returns opportunity counts, pipeline value, "
        "weighted pipeline, average probability, and percentage shares. "
        "Optionally filter by region. Do not use for overall pipeline "
        "totals alone or actual bookings."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "region": {
                "type": ["string", "null"],
                "description": (
                    "Optional sales region, such as North or South. "
                    "Use null when no region is specified."
                ),
            }
        },
        "required": ["region"],
        "additionalProperties": False,
    },
    "strict": True,
}

REVOPS_TOOLS = [
    GET_PIPELINE_OVERVIEW_TOOL,
    GET_PIPELINE_STAGE_DISTRIBUTION_TOOL,
    GET_BOOKINGS_BY_MONTH_TOOL,
    GET_ACCOUNT_SUMMARIES_TOOL,
    GET_WIN_RATE_BY_OWNER_TOOL,
    GET_SALESPERSON_PERFORMANCE_TOOL,
]