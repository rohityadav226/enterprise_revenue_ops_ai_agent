import asyncio
import json
import logging

from datetime import datetime, timezone
from pathlib import Path

from app.database import SessionLocal

from app.services.llm.openai_provider import (
    OpenAIProvider,
)

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.access_control import (
    create_document_access_context,
)

from app.services.rag.retrieval_service import (
    semantic_search,
)

from app.services.rag.rag_answer_service import (
    generate_grounded_answer,
)

from app.services.rag.evaluation_service import (
    evaluate_retrieval,
    evaluate_required_facts,
    evaluate_citations,
    build_evaluation_summary,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logger = logging.getLogger(__name__)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

EVALUATION_DIR = (
    PROJECT_ROOT
    / "app"
    / "data"
    / "knowledge_base"
    / "evaluation"
)

DATASET_PATH = (
    EVALUATION_DIR / "rag_eval_set.json"
)

REPORT_PATH = (
    EVALUATION_DIR / "evaluation_report.json"
)


# Evaluation-only identity.
# This is not a production authorization mechanism.
EVALUATION_ACCESS_CONTEXT = create_document_access_context(
    subject_id="rag-evaluation",
    role_names=["admin"],
)


def load_evaluation_dataset():

    if not DATASET_PATH.exists():

        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATASET_PATH}"
        )

    dataset = json.loads(
        DATASET_PATH.read_text(
            encoding="utf-8"
        )
    )

    cases = dataset.get("cases")

    if not isinstance(cases, list) or not cases:

        raise ValueError(
            "Evaluation dataset must contain cases."
        )

    return dataset


async def run_evaluation():

    dataset = load_evaluation_dataset()

    provider = OpenAIProvider()

    embedding_service = EmbeddingService(
        client=provider.client
    )

    db = SessionLocal()

    case_results = []

    top_k = dataset.get(
        "default_top_k",
        5,
    )

    try:

        for case in dataset["cases"]:

            case_id = case["case_id"]
            question = case["question"]

            logger.info(
                "Evaluating case %s",
                case_id,
            )

            # 1. Retrieve relevant document chunks.
            retrieved_chunks = await semantic_search(
                db=db,
                embedding_service=embedding_service,
                query=question,
                top_k=top_k,
                access_context=EVALUATION_ACCESS_CONTEXT,
            )

            # 2. Generate a grounded answer.
            answer_result = await generate_grounded_answer(
                provider=provider,
                question=question,
                retrieved_chunks=retrieved_chunks,
            )

            relevant_document_ids = (
                case["relevant_document_ids"]
            )

            # 3. Evaluate retrieval relevance.
            retrieval_metrics = evaluate_retrieval(
                retrieved_chunks=retrieved_chunks,
                relevant_document_ids=relevant_document_ids,
                top_k=top_k,
            )

            # 4. Evaluate coverage of expected facts.
            fact_metrics = evaluate_required_facts(
                answer=answer_result["answer"],
                required_fact_groups=case["required_fact_groups"],
            )

            # 5. Evaluate citation relevance.
            citation_metrics = evaluate_citations(
                citations=answer_result["citations"],
                relevant_document_ids=relevant_document_ids,
                answerable=case["answerable"],
            )

            # 6. Record results for review.
            result = {
                "case_id": case_id,
                "question": question,
                "answerable": case["answerable"],

                "reference_answer": case["reference_answer"],

                "generated_answer": answer_result["answer"],

                "insufficient_evidence": (
                    answer_result["insufficient_evidence"]
                ),

                "retrieved_chunk_count": len(
                    retrieved_chunks
                ),

                "retrieved_chunks": [
                    {
                        "document_id": chunk["document_id"],
                        "document_title": chunk["document_title"],
                        "section_path": chunk["section_path"],
                        "similarity_score": chunk["similarity_score"],
                        "chunk_id": chunk["chunk_id"],
                    }
                    for chunk in retrieved_chunks
                ],

                "retrieval": retrieval_metrics,

                "required_fact_coverage": fact_metrics,

                "citations": citation_metrics,

                "citation_sources": (
                    answer_result["citations"]
                ),

                "generation": (
                    answer_result["generation"]
                ),

                # These require human review.
                "manual_review": {
                    "answer_correct": None,
                    "groundedness_pass": None,
                    "review_notes": None,
                },
            }

            case_results.append(result)

            logger.info(
                "Case completed | case_id=%s | chunks=%s",
                case_id,
                len(retrieved_chunks),
            )

        # 7. Calculate aggregate metrics.
        summary = build_evaluation_summary(
            case_results
        )

        report = {
            "evaluation_name": dataset["dataset_name"],
            "dataset_version": dataset["dataset_version"],
            "run_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "top_k": top_k,

            "embedding_model": embedding_service.model,

            "summary": summary,

            "cases": case_results,
        }

        EVALUATION_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        REPORT_PATH.write_text(
            json.dumps(
                report,
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        print("\nRAG EVALUATION COMPLETED\n")

        print(
            json.dumps(
                summary,
                indent=4,
            )
        )

        print("\nReport saved at:")
        print(REPORT_PATH)

    finally:

        db.close()

        await provider.close()


if __name__ == "__main__":

    asyncio.run(run_evaluation())