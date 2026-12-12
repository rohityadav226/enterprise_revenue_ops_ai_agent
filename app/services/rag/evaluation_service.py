def evaluate_retrieval(
    retrieved_chunks: list[dict],
    relevant_document_ids: list[str],
    top_k: int,
) -> dict:
    """
    Evaluate retrieval at document level.

    Multiple chunks from the same document count as
    one unique retrieved document for precision/recall.
    """

    expected = set(relevant_document_ids)

    retrieved = retrieved_chunks[:top_k]

    retrieved_document_ids = list(
        dict.fromkeys(
            chunk["document_id"]
            for chunk in retrieved
        )
    )

    if not expected:

        return {
            "applicable": False,
            "reason": "No expected source documents.",
            "unexpected_retrieved_document_count": len(
                retrieved_document_ids
            ),
        }

    matching_documents = (
        set(retrieved_document_ids) & expected
    )

    # Unique-document precision.
    precision = (
        len(matching_documents)
        / len(retrieved_document_ids)
        if retrieved_document_ids
        else 0.0
    )

    # Source-document recall.
    recall = (
        len(matching_documents)
        / len(expected)
    )

    # Find the rank of the first relevant chunk.
    first_relevant_rank = None

    for rank, chunk in enumerate(
        retrieved,
        start=1,
    ):

        if chunk["document_id"] in expected:

            first_relevant_rank = rank
            break

    reciprocal_rank = (
        1 / first_relevant_rank
        if first_relevant_rank is not None
        else 0.0
    )

    return {
        "applicable": True,
        "hit_at_k": int(bool(matching_documents)),
        "precision_at_k": precision,
        "recall_at_k": recall,
        "reciprocal_rank": reciprocal_rank,
        "first_relevant_rank": first_relevant_rank,
        "expected_document_ids": sorted(expected),
        "retrieved_document_ids": retrieved_document_ids,
        "matched_document_ids": sorted(matching_documents),
    }


def evaluate_required_facts(
    answer: str,
    required_fact_groups: list[list[str]],
) -> dict:
    """
    Evaluate coverage of expected answer facts.

    Each group represents one required fact.
    At least one alternative phrase must be found
    in the answer for that group to pass.

    This is a lexical proxy, not a semantic correctness
    or groundedness guarantee.
    """

    if not required_fact_groups:

        return {
            "applicable": False,
            "coverage": None,
            "matched_groups": 0,
            "total_groups": 0,
            "details": [],
        }

    normalized_answer = answer.casefold()

    details = []

    for alternatives in required_fact_groups:

        matched = [
            phrase
            for phrase in alternatives
            if phrase.casefold() in normalized_answer
        ]

        details.append({
            "expected_alternatives": alternatives,
            "matched_phrases": matched,
            "passed": bool(matched),
        })

    matched_groups = sum(
        item["passed"]
        for item in details
    )

    coverage = (
        matched_groups / len(details)
    )

    return {
        "applicable": True,
        "coverage": round(coverage, 4),
        "matched_groups": matched_groups,
        "total_groups": len(details),
        "details": details,
    }


def evaluate_citations(
    citations: list[dict],
    relevant_document_ids: list[str],
    answerable: bool,
) -> dict:
    """
    Evaluate citation relevance against expected sources.

    Citation IDs have already been checked by the
    grounded answer service against the retrieved evidence.
    """

    if not answerable:

        correct_abstention = len(citations) == 0

        return {
            "applicable": True,
            "citation_precision": None,
            "citation_coverage": None,
            "correct_abstention_without_citation": (
                correct_abstention
            ),
        }

    expected = set(relevant_document_ids)

    cited_documents = [
        citation["document_id"]
        for citation in citations
    ]

    correct_citations = [
        document_id
        for document_id in cited_documents
        if document_id in expected
    ]

    precision = (
        len(correct_citations) / len(citations)
        if citations
        else 0.0
    )

    unique_cited_relevant = (
        set(correct_citations) & expected
    )

    coverage = (
        len(unique_cited_relevant) / len(expected)
        if expected
        else 0.0
    )

    return {
        "applicable": True,
        "citation_precision": round(precision, 4),
        "citation_coverage": round(coverage, 4),
        "has_citation": bool(citations),
        "cited_document_ids": sorted(
            set(cited_documents)
        ),
        "correct_document_ids": sorted(
            unique_cited_relevant
        ),
    }


def build_evaluation_summary(
    case_results: list[dict],
) -> dict:
    """
    Calculate aggregate metrics across the evaluation set.
    """

    answerable = [
        item
        for item in case_results
        if item["answerable"]
    ]

    unanswerable = [
        item
        for item in case_results
        if not item["answerable"]
    ]

    retrieval_results = [
        item["retrieval"]
        for item in answerable
        if item["retrieval"]["applicable"]
    ]

    citation_results = [
        item["citations"]
        for item in answerable
        if item["citations"]["applicable"]
    ]

    fact_results = [
        item["required_fact_coverage"]
        for item in answerable
        if item["required_fact_coverage"]["applicable"]
    ]

    def average(values):

        return (
            round(sum(values) / len(values), 4)
            if values
            else None
        )

    unsupported_correct = sum(
        item["insufficient_evidence"]
        and item["citations"][
            "correct_abstention_without_citation"
        ]
        for item in unanswerable
    )

    return {
        "total_cases": len(case_results),
        "answerable_cases": len(answerable),
        "unanswerable_cases": len(unanswerable),

        "retrieval": {
            "hit_rate_at_k": average([
                item["hit_at_k"]
                for item in retrieval_results
            ]),

            "precision_at_k": average([
                item["precision_at_k"]
                for item in retrieval_results
            ]),

            "recall_at_k": average([
                item["recall_at_k"]
                for item in retrieval_results
            ]),

            "mean_reciprocal_rank": average([
                item["reciprocal_rank"]
                for item in retrieval_results
            ]),
        },

        "answer": {
            "required_fact_coverage": average([
                item["coverage"]
                for item in fact_results
            ]),
            "manual_review_required": True,
        },

        "citations": {
            "average_citation_precision": average([
                item["citation_precision"]
                for item in citation_results
            ]),

            "average_citation_coverage": average([
                item["citation_coverage"]
                for item in citation_results
            ]),
        },

        "unsupported_questions": {
            "correct_abstentions": unsupported_correct,
            "total": len(unanswerable),
            "abstention_accuracy": average([
                int(
                    item["insufficient_evidence"]
                    and item["citations"][
                        "correct_abstention_without_citation"
                    ]
                )
                for item in unanswerable
            ]),
        },
    }