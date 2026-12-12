import asyncio
import logging

from app.database import SessionLocal

from app.services.llm.openai_provider import (
    OpenAIProvider,
)

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.retrieval_service import (
    semantic_search,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)


# Development-only identity.
# Confirm this role exists in the allowed_roles
# of the documents you intend to search.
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

        query = (
            "Who needs to approve a discount "
            "greater than twenty percent?"
        )

        print("\nQuestion:", query)

        results = await semantic_search(
            db=db,
            embedding_service=embedding_service,
            query=query,
            top_k=5,
            access_context=DEV_ACCESS_CONTEXT,
        )

        print(
            f"\nRetrieved {len(results)} chunks.\n"
        )

        for index, result in enumerate(
            results,
            start=1,
        ):

            print("=" * 70)

            print(f"Result: {index}")

            print(
                "Similarity:",
                result["similarity_score"]
            )

            print(
                "Cosine distance:",
                result["cosine_distance"]
            )

            print(
                "Document:",
                result["document_title"]
            )

            print(
                "Document ID:",
                result["document_id"]
            )

            print(
                "Section:",
                result["section_path"]
            )

            print(
                "Source:",
                result["source_file"]
            )

            print("\nContent:\n")

            print(result["content"])

        print("=" * 70)

    finally:

        db.close()

        await provider.close()


if __name__ == "__main__":

    asyncio.run(main())