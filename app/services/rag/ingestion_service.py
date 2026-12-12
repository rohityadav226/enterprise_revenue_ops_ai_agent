import json

from dataclasses import asdict
from pathlib import Path

from app.services.rag.document_parser import (
    parse_markdown_file,
)

from app.services.rag.chunking import (
    chunk_markdown,
)

from app.services.rag.document_security import (
    assert_document_is_safe,
)

def load_manifest(
    manifest_path: Path,
) -> dict:

    manifest = json.loads(
        manifest_path.read_text(
            encoding="utf-8"
        )
    )

    if not isinstance(manifest.get("documents"), list):
        raise ValueError(
            "Manifest must contain a documents list."
        )

    entries = manifest["documents"]

    filenames = [
        entry["file"]
        for entry in entries
    ]

    if len(filenames) != len(set(filenames)):
        raise ValueError(
            "Manifest contains duplicate filenames."
        )

    return {
        entry["file"]: entry
        for entry in entries
    }


def validate_manifest_metadata(
    document,
    manifest_entry: dict,
) -> None:
    """
    Cross-check frontmatter against the document manifest.
    """

    metadata = document.metadata

    fields = [
        "document_id",
        "title",
        "document_type",
        "classification",
        "allowed_roles",
    ]

    for field in fields:

        metadata_value = getattr(
            metadata,
            field
        )

        manifest_value = manifest_entry.get(
            field
        )

        if metadata_value != manifest_value:

            raise ValueError(
                f"Metadata mismatch in {document.source_file}: "
                f"{field}"
            )


def ingest_knowledge_base(
    raw_dir: Path,
    manifest_path: Path,
    output_dir: Path,
    max_chars: int = 1800,
    overlap_chars: int = 200,
) -> dict:
    """
    Parse source documents, validate metadata,
    generate chunks, and write JSONL output.
    """

    if not raw_dir.exists():
        raise FileNotFoundError(raw_dir)

    if not manifest_path.exists():
        raise FileNotFoundError(manifest_path)

    manifest = load_manifest(
        manifest_path
    )

    source_files = sorted(
        raw_dir.glob("*.md")
    )

    expected_files = set(
        manifest.keys()
    )

    actual_files = {
        file.name
        for file in source_files
    }

    if actual_files != expected_files:

        missing = expected_files - actual_files
        unexpected = actual_files - expected_files

        raise ValueError(
            f"Knowledge corpus file mismatch. "
            f"Missing: {sorted(missing)}. "
            f"Unexpected: {sorted(unexpected)}."
        )

    all_chunks = []
    document_reports = []

    for file_path in source_files:

        # Security scan before parsing and chunking.
        assert_document_is_safe(
            file_path
        )

        document = parse_markdown_file(
            file_path
        )

        # Step 2: Validate metadata against manifest.
        validate_manifest_metadata(
            document,
            manifest[file_path.name],
        )

        # Step 3: Generate chunks.
        chunks = chunk_markdown(
            document=document,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )

        all_chunks.extend(chunks)

        document_reports.append({
            "document_id": document.metadata.document_id,
            "title": document.metadata.title,
            "source_file": document.source_file,
            "classification": document.metadata.classification,
            "chunks_created": len(chunks),
        })

    # Step 4: Prepare output directory.
    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # Step 5: Write chunks in JSON Lines format.
    chunks_path = output_dir / "chunks.jsonl"

    with chunks_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        for chunk in all_chunks:

            record = asdict(chunk)

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                ) + "\n"
            )

    # Step 6: Create ingestion report.
    report = {
        "corpus_name": "NexusFlow Synthetic Internal Knowledge Corpus",
        "corpus_version": "1.0",

        "documents_processed": len(document_reports),
        "chunks_created": len(all_chunks),

        "chunking_configuration": {
            "max_body_characters": max_chars,
            "overlap_characters": overlap_chars,
        },

        "documents": document_reports,

        "output_file": str(chunks_path),
    }

    report_path = (
        output_dir / "ingestion_report.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return report