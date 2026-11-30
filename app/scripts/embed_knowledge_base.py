import asyncio
import json
import logging

from datetime import date
from pathlib import Path

from app.database import SessionLocal

from app.services.llm.openai_provider import (
    OpenAIProvider,
)

from app.services.rag.constants import (
    EMBEDDING_BATCH_SIZE,
)

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.knowledge_repository import (
    upsert_knowledge_chunks,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logger = logging.getLogger(__name__)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DIR = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "processed"
)

CHUNKS_PATH = (
    PROCESSED_DIR / "chunks.jsonl"
)

REPORT_PATH = (
    PROCESSED_DIR / "embedding_report.json"
)


def load_chunks() -> list[dict]:
    """
    Read processed document chunks from JSONL.
    """

    if not CHUNKS_PATH.exists():

        raise FileNotFoundError(
            f"Chunk file not found: {CHUNKS_PATH}"
        )

    chunks = []

    with CHUNKS_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                record = json.loads(line)

            except json.JSONDecodeError as exc:

                raise ValueError(
                    f"Invalid JSONL at line {line_number}"
                ) from exc

            if not record.get("content"):
                raise ValueError(
                    f"Missing chunk content at line {line_number}"
                )

            chunks.append(record)

    if not chunks:

        raise ValueError(
            "No document chunks available for embedding."
        )

    return chunks


def build_storage_record(
    chunk: dict,
    embedding: list[float],
    embedding_model: str,
    dimensions: int,
) -> dict:
    """
    Map a processed JSONL chunk into the database model.
    """

    return {
        "chunk_id": chunk["chunk_id"],
        "document_id": chunk["document_id"],
        "document_title": chunk["document_title"],
        "document_type": chunk["document_type"],
        "version": chunk["version"],
        "effective_date": date.fromisoformat(
            chunk["effective_date"]
        ),
        "owner": chunk["owner"],

        "classification": chunk["classification"],
        "allowed_roles": chunk["allowed_roles"],
        "tags": chunk["tags"],

        "source_file": chunk["source_file"],
        "section_path": chunk["section_path"],
        "chunk_index": chunk["chunk_index"],
        "chunk_count": chunk["chunk_count"],

        "content": chunk["content"],
        "body_char_count": chunk["body_char_count"],
        "content_hash": chunk["content_hash"],

        "embedding_model": embedding_model,
        "embedding_dimensions": dimensions,
        "embedding": embedding,
    }


async def main():

    chunks = load_chunks()

    logger.info(
        "Loaded %s document chunks.",
        len(chunks),
    )

    # Reuse the existing OpenAI provider client.
    provider = OpenAIProvider()

    db = SessionLocal()

    embedding_service = EmbeddingService(
        client=provider.client
    )

    total_stored = 0
    total_tokens = 0

    try:

        for start in range(
            0,
            len(chunks),
            EMBEDDING_BATCH_SIZE,
        ):

            batch = chunks[
                start:start + EMBEDDING_BATCH_SIZE
            ]

            texts = [
                chunk["content"]
                for chunk in batch
            ]

            logger.info(
                "Generating embeddings: batch %s, chunks %s",
                start // EMBEDDING_BATCH_SIZE + 1,
                len(batch),
            )

            # 1. Generate embeddings.
            result = await embedding_service.embed_texts(
                texts
            )

            total_tokens += result.input_tokens

            # 2. Combine vectors with source metadata.
            records = []

            for chunk, vector in zip(
                batch,
                result.embeddings,
                strict=True,
            ):

                record = build_storage_record(
                    chunk=chunk,
                    embedding=vector,
                    embedding_model=result.model,
                    dimensions=result.dimensions,
                )

                records.append(record)

            # 3. Store embeddings in PostgreSQL.
            stored = upsert_knowledge_chunks(
                db=db,
                records=records,
            )

            total_stored += stored

            logger.info(
                "Batch stored successfully | records=%s | tokens=%s",
                stored,
                result.input_tokens,
            )

        report = {
            "status": "completed",
            "source_chunks": len(chunks),
            "records_written": total_stored,
            "embedding_model": embedding_service.model,
            "embedding_dimensions": embedding_service.dimensions,
            "batch_size": EMBEDDING_BATCH_SIZE,
            "embedding_input_tokens": total_tokens,
        }

        REPORT_PATH.write_text(
            json.dumps(
                report,
                indent=4,
            ),
            encoding="utf-8",
        )

        logger.info(
            "Knowledge embedding completed: %s",
            report,
        )

    except Exception:

        db.rollback()

        logger.exception(
            "Knowledge embedding pipeline failed."
        )

        raise

    finally:

        db.close()

        await provider.close()


if __name__ == "__main__":

    asyncio.run(main())