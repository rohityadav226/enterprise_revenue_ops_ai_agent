import json

from datetime import date
from pathlib import Path

import pytest

from app.services.rag.document_parser import (
    DocumentMetadata,
    ParsedDocument,
    parse_markdown_file,
)

from app.services.rag.chunking import (
    chunk_markdown,
    _tail_by_words,
)

from app.services.rag.ingestion_service import (
    ingest_knowledge_base,
)


def make_sample_document():

    metadata = DocumentMetadata(
        document_id="NXF-TEST-001",
        title="Test Sales Policy",
        document_type="sales_policy",
        version="1.0",
        effective_date=date(2026, 1, 1),
        owner="Revenue Operations",
        classification="internal",
        allowed_roles=[
            "sales_manager",
            "admin",
        ],
        tags=[
            "sales",
            "testing",
        ],
    )

    body = """
# Test Sales Policy

## Approval Rules

Sales representatives must document all discount requests.

Discounts above the standard threshold require manager approval.

The sales leader must approve larger commercial exceptions.

## Opportunity Management

Every active opportunity must have a documented next step.

Managers should review overdue opportunities regularly.
"""

    return ParsedDocument(
        metadata=metadata,
        source_file="test_sales_policy.md",
        body=body,
    )


def test_parse_markdown_frontmatter(tmp_path):

    file_path = tmp_path / "test_policy.md"

    file_path.write_text(
        """---
document_id: NXF-TEST-001
title: Test Policy
document_type: sales_policy
version: "1.0"
effective_date: 2026-01-01
owner: Revenue Operations
classification: internal
allowed_roles:
  - sales_manager
tags:
  - sales
---

# Test Policy

This is a test document.
""",
        encoding="utf-8",
    )

    document = parse_markdown_file(
        file_path
    )

    assert document.metadata.document_id == "NXF-TEST-001"

    assert document.metadata.title == "Test Policy"

    assert document.metadata.effective_date == date(
        2026, 1, 1
    )

    assert "# Test Policy" in document.body


def test_parser_rejects_missing_frontmatter(tmp_path):

    file_path = tmp_path / "invalid.md"

    file_path.write_text(
        "# Missing metadata\nSome content.",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="frontmatter"):

        parse_markdown_file(file_path)


def test_chunking_preserves_document_metadata():

    document = make_sample_document()

    chunks = chunk_markdown(
        document,
        max_chars=140,
        overlap_chars=30,
    )

    assert len(chunks) > 1

    assert chunks[0].document_id == "NXF-TEST-001"

    assert chunks[0].document_title == "Test Sales Policy"

    assert chunks[0].classification == "internal"

    assert chunks[0].allowed_roles == [
        "sales_manager",
        "admin",
    ]

    assert chunks[0].tags == [
        "sales",
        "testing",
    ]


def test_chunk_size_and_stable_identifiers():

    document = make_sample_document()

    chunks = chunk_markdown(
        document,
        max_chars=140,
        overlap_chars=30,
    )

    assert all(
        chunk.body_char_count <= 140
        for chunk in chunks
    )

    assert chunks[0].chunk_index == 1

    assert chunks[0].chunk_count == len(chunks)

    assert all(
        chunk.chunk_count == len(chunks)
        for chunk in chunks
    )

    assert chunks[0].chunk_id == (
        "NXF-TEST-001:v1.0:chunk-0001"
    )

    assert all(
        len(chunk.content_hash) == 64
        for chunk in chunks
    )


def test_complete_ingestion_pipeline(tmp_path):

    raw_dir = tmp_path / "raw"

    output_dir = tmp_path / "processed"

    raw_dir.mkdir()

    source_file = raw_dir / "test_policy.md"

    source_file.write_text(
        """---
document_id: NXF-TEST-001
title: Test Policy
document_type: sales_policy
version: "1.0"
effective_date: 2026-01-01
owner: Revenue Operations
classification: internal
allowed_roles:
  - sales_manager
tags:
  - sales
---

# Test Policy

This is a policy used to validate the ingestion pipeline.
""",
        encoding="utf-8",
    )

    manifest_path = tmp_path / "manifest.json"

    manifest_path.write_text(
        json.dumps({
            "corpus_name": "Test Corpus",
            "documents": [
                {
                    "document_id": "NXF-TEST-001",
                    "file": "test_policy.md",
                    "title": "Test Policy",
                    "document_type": "sales_policy",
                    "classification": "internal",
                    "allowed_roles": [
                        "sales_manager"
                    ],
                }
            ],
        }),
        encoding="utf-8",
    )

    report = ingest_knowledge_base(
        raw_dir=raw_dir,
        manifest_path=manifest_path,
        output_dir=output_dir,
    )

    assert report["documents_processed"] == 1

    assert report["chunks_created"] >= 1

    assert (output_dir / "chunks.jsonl").exists()

    assert (output_dir / "ingestion_report.json").exists()

    with (output_dir / "chunks.jsonl").open(
        encoding="utf-8"
    ) as file:

        records = [
            json.loads(line)
            for line in file
            if line.strip()
        ]

    assert records[0]["document_id"] == "NXF-TEST-001"

    assert records[0]["classification"] == "internal"

def test_chunk_overlap_preserves_previous_context():

    document = make_sample_document()

    chunks = chunk_markdown(
        document,
        max_chars=140,
        overlap_chars=30,
    )

    assert len(chunks) > 1

    first_body = chunks[0].content.split(
        "\n\n",
        1
    )[1]

    second_body = chunks[1].content.split(
        "\n\n",
        1
    )[1]

    expected_overlap = _tail_by_words(
        first_body,
        max_chars=30,
    )

    assert expected_overlap

    assert second_body.startswith(
        expected_overlap
    )