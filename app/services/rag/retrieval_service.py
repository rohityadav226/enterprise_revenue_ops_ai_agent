from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from starlette.concurrency import run_in_threadpool

from app.models.knowledge_chunk import KnowledgeChunkModel

from app.services.rag.constants import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSIONS,
    DEFAULT_TOP_K,
    MAX_TOP_K,
)

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.access_control import (
    DocumentAccessContext,
)

def validate_search_parameters(
    query: str,
    top_k: int,
    allowed_roles: list[str],
    min_similarity: float | None,
):
    if not isinstance(query, str) or not query.strip():
        raise ValueError(
            "Search query cannot be empty."
        )

    if not isinstance(top_k, int) or isinstance(top_k, bool):
        raise ValueError(
            "top_k must be an integer."
        )

    if not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(
            f"top_k must be between 1 and {MAX_TOP_K}."
        )

    if not allowed_roles:
        raise ValueError(
            "At least one authorized role is required."
        )

    if any(
        not isinstance(role, str) or not role.strip()
        for role in allowed_roles
    ):
        raise ValueError(
            "Authorized roles must be non-empty strings."
        )

    if min_similarity is not None:

        if not -1.0 <= min_similarity <= 1.0:
            raise ValueError(
                "min_similarity must be between -1 and 1."
            )


def search_knowledge_chunks(
    db: Session,
    query_embedding: list[float],
    top_k: int = DEFAULT_TOP_K,
    access_context: DocumentAccessContext | None = None,
    document_id: str | None = None,
    document_type: str | None = None,
    classification: str | None = None,
    tags: list[str] | None = None,
    min_similarity: float | None = None,
) -> list[dict]:
    """
    Retrieve the nearest eligible knowledge chunks
    using cosine distance.

    Metadata and authorization filters are applied
    before ordering and limiting results.
    """
    if access_context is None:
        raise ValueError(
            "Document access context is required."
        )

    if not access_context.roles:
        raise ValueError(
            "Document access context has no roles."
        )

    allowed_roles = list(access_context.roles)

    if not query_embedding or len(query_embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError(
            f"Query embedding must contain exactly "
            f"{EMBEDDING_DIMENSIONS} dimensions."
        )

    validate_search_parameters(
        query="vector search",
        top_k=top_k,
        allowed_roles=allowed_roles,
        min_similarity=min_similarity,
    )

    # Calculate cosine distance against the stored vector.
    distance_expression = (
        KnowledgeChunkModel.embedding.cosine_distance(
            query_embedding
        )
    )

    # Convert distance to cosine similarity.
    similarity_expression = (
        1.0 - distance_expression
    ).label("similarity_score")

    statement = (
        select(
            KnowledgeChunkModel,
            distance_expression.label("cosine_distance"),
            similarity_expression,
        )
        .where(
            KnowledgeChunkModel.embedding_model == EMBEDDING_MODEL,
            KnowledgeChunkModel.embedding_dimensions == EMBEDDING_DIMENSIONS,
        )
    )

    # Authorization filter: a document must allow at
    # least one of the authenticated user's roles.
    role_conditions = [
        KnowledgeChunkModel.allowed_roles.contains([role])
        for role in set(allowed_roles)
    ]

    statement = statement.where(
        or_(*role_conditions)
    )

    # Optional document metadata filters.
    if document_id:
        statement = statement.where(
            KnowledgeChunkModel.document_id == document_id
        )

    if document_type:
        statement = statement.where(
            KnowledgeChunkModel.document_type == document_type
        )

    if classification:
        statement = statement.where(
            KnowledgeChunkModel.classification == classification
        )

    # Match documents containing at least one requested tag.
    if tags:

        tag_conditions = [
            KnowledgeChunkModel.tags.contains([tag])
            for tag in set(tags)
        ]

        statement = statement.where(
            or_(*tag_conditions)
        )

    # Optional minimum similarity threshold.
    if min_similarity is not None:

        maximum_distance = 1.0 - min_similarity

        statement = statement.where(
            distance_expression <= maximum_distance
        )

    # Nearest results first, then top-K.
    statement = (
        statement
        .order_by(distance_expression.asc())
        .limit(top_k)
    )

    rows = db.execute(statement).all()

    results = []

    for chunk, cosine_distance, similarity_score in rows:

        results.append({
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "document_title": chunk.document_title,
            "document_type": chunk.document_type,
            "version": chunk.version,
            "source_file": chunk.source_file,
            "section_path": chunk.section_path,

            "classification": chunk.classification,

            "similarity_score": round(
                float(similarity_score), 6
            ),

            "cosine_distance": round(
                float(cosine_distance), 6
            ),

            "content": chunk.content,
        })

    return results


async def semantic_search(
    db: Session,
    embedding_service: EmbeddingService,
    query: str,
    top_k: int = DEFAULT_TOP_K,
    access_context: DocumentAccessContext | None = None,
    document_id: str | None = None,
    document_type: str | None = None,
    classification: str | None = None,
    tags: list[str] | None = None,
    min_similarity: float | None = None,
) -> list[dict]:
    """
    Generate a query embedding, then retrieve
    matching knowledge chunks.
    """

    if access_context is None:
        raise ValueError(
            "Document access context is required."
        )

    validate_search_parameters(
        query=query,
        top_k=top_k,
        allowed_roles=list(access_context.roles),
        min_similarity=min_similarity,
    )

    # 1. Generate embedding for the user's question.
    embedding_result = await embedding_service.embed_texts(
        [query.strip()]
    )

    query_embedding = embedding_result.embeddings[0]

    # 2. Execute synchronous SQLAlchemy retrieval
    # outside the async event loop.
    results = await run_in_threadpool(
        search_knowledge_chunks,
        db,
        query_embedding,
        top_k,
        access_context,
        document_id,
        document_type,
        classification,
        tags,
        min_similarity,
    )

    return results