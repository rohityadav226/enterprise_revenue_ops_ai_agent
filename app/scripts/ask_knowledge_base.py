import asyncio
import json
import logging

from app.database import SessionLocal

from app.services.llm.openai_provider import (
    OpenAIProvider,
)

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.rag_answer_service import (
    answer_knowledge_question,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logger = logging.getLogger(__name__)


# Development-only role.
from app.services.rag.access_control import (
    create_document_access_context,
)

DEV_ACCESS_CONTEXT = create_document_access_context(
    subject_id="local-development",
    role_names=["admin"],
)


async def main():

    provider = OpenAIProvider()

    db = SessionLocal()

    embedding_service = EmbeddingService(
        client=provider.client
    )

    try:

        question = (
            "Who needs to approve a discount "
            "greater than 20 percent?"
        )

        result = await answer_knowledge_question(
            db=db,
            embedding_service=embedding_service,
            provider=provider,
            question=question,
            access_context=DEV_ACCESS_CONTEXT,
            top_k=5,
        )

        print("\nQUESTION")
        print(question)

        print("\nGROUNDED ANSWER")

        print(
            result["answer"]
        )

        print("\nSOURCE CITATIONS")

        print(
            json.dumps(
                result["citations"],
                indent=4,
            )
        )

        print("\nINSUFFICIENT EVIDENCE")

        print(
            result["insufficient_evidence"]
        )

        print("\nGENERATION METRICS")

        print(
            json.dumps(
                result["generation"],
                indent=4,
            )
        )

    except Exception:

        logger.exception(
            "RAG answer generation failed."
        )

        raise

    finally:

        db.close()

        await provider.close()


if __name__ == "__main__":

    asyncio.run(main())