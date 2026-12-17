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
            "The exact evidence identifiers used in the answer. "
            "Use A1 for analytics evidence and S1, S2, etc. "
            "for retrieved document evidence. "
            "Only use identifiers supplied in the prompt."
        )
    )

    insufficient_evidence: bool = Field(
        description=(
            "True when the supplied evidence cannot "
            "adequately answer the question."
        )
    )