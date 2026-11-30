from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)

from sqlalchemy.dialects.postgresql import JSONB

from sqlalchemy.orm import Mapped, mapped_column

from pgvector.sqlalchemy import VECTOR

from app.database import Base

from app.services.rag.constants import (
    EMBEDDING_DIMENSIONS,
)


class KnowledgeChunkModel(Base):

    __tablename__ = "knowledge_chunks"

    __table_args__ = (
        UniqueConstraint(
            "chunk_id",
            name="uq_knowledge_chunks_chunk_id",
        ),

        Index(
            "ix_knowledge_chunks_document_id",
            "document_id",
        ),

        Index(
            "ix_knowledge_chunks_classification",
            "classification",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    # Source identifiers
    chunk_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    document_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    document_title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    document_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    effective_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    owner: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    # Access and classification metadata
    classification: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    allowed_roles: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
    )

    tags: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
    )

    # Source location
    source_file: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    section_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    chunk_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Actual searchable text
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    body_char_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Embedding information
    embedding_model: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    embedding_dimensions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    embedding: Mapped[list[float]] = mapped_column(
        VECTOR(EMBEDDING_DIMENSIONS),
        nullable=False,
    )

    # Database timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )