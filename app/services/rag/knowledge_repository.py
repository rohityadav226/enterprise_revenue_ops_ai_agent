from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.knowledge_chunk import KnowledgeChunkModel


def upsert_knowledge_chunks(
    db: Session,
    records: list[dict],
) -> int:
    """
    Insert knowledge chunks or update existing chunks.

    chunk_id is the unique conflict key.
    """

    if not records:
        return 0

    statement = insert(
        KnowledgeChunkModel
    ).values(records)

    update_fields = [
        "document_id",
        "document_title",
        "document_type",
        "version",
        "effective_date",
        "owner",
        "classification",
        "allowed_roles",
        "tags",
        "source_file",
        "section_path",
        "chunk_index",
        "chunk_count",
        "content",
        "body_char_count",
        "content_hash",
        "embedding_model",
        "embedding_dimensions",
        "embedding",
    ]

    update_values = {
        field: getattr(statement.excluded, field)
        for field in update_fields
    }

    update_values["updated_at"] = func.now()

    statement = statement.on_conflict_do_update(
        index_elements=[
            KnowledgeChunkModel.chunk_id
        ],
        set_=update_values,
    )

    try:

        db.execute(statement)
        db.commit()

        return len(records)

    except Exception:

        db.rollback()
        raise