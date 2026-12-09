from pydantic import BaseModel, ConfigDict, Field

class GroundedAnswerOutput(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    answer: str = Field(
        description=(
            "A business-friendly answer based only on "
            "the supplied retrieved evidence. Include "
            "inline source markers such as [S1]."
        )
    )

    source_ids: list[str] = Field(
        description=(
            "The exact source IDs used in the answer. "
            "Only use IDs supplied in the evidence."
        )
    )

    insufficient_evidence: bool = Field(
        description=(
            "True when the supplied evidence cannot "
            "adequately answer the question."
        )
    )