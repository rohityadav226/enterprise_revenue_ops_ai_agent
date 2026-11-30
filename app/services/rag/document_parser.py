from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from pydantic import BaseModel, ConfigDict, Field


class DocumentMetadata(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    document_id: str
    title: str
    document_type: str
    version: str
    effective_date: date
    owner: str
    classification: str

    allowed_roles: list[str] = Field(
        min_length=1
    )

    tags: list[str] = Field(
        default_factory=list
    )


@dataclass(frozen=True)
class ParsedDocument:

    metadata: DocumentMetadata
    source_file: str
    body: str


def parse_markdown_file(
    file_path: Path,
) -> ParsedDocument:
    """
    Parse a Markdown document containing YAML frontmatter.

    Returns validated metadata and the document body.
    """

    raw_content = file_path.read_text(
        encoding="utf-8"
    )

    # Remove a possible UTF-8 BOM.
    raw_content = raw_content.lstrip("\ufeff")

    lines = raw_content.splitlines()

    if not lines or lines[0].strip() != "---":
        raise ValueError(
            f"Missing YAML frontmatter: {file_path.name}"
        )

    # Locate the closing YAML delimiter.
    closing_index = None

    for index in range(1, len(lines)):

        if lines[index].strip() == "---":
            closing_index = index
            break

    if closing_index is None:
        raise ValueError(
            f"Unclosed YAML frontmatter: {file_path.name}"
        )

    frontmatter_text = "\n".join(
        lines[1:closing_index]
    )

    body = "\n".join(
        lines[closing_index + 1:]
    ).strip()

    # Safely parse YAML.
    try:

        metadata_data = yaml.safe_load(
            frontmatter_text
        )

    except yaml.YAMLError as exc:

        raise ValueError(
            f"Invalid YAML frontmatter: {file_path.name}"
        ) from exc

    if not isinstance(metadata_data, dict):
        raise ValueError(
            f"YAML frontmatter must be a mapping: {file_path.name}"
        )

    # Validate document metadata.
    metadata = DocumentMetadata.model_validate(
        metadata_data
    )

    if not body:
        raise ValueError(
            f"Document body is empty: {file_path.name}"
        )

    return ParsedDocument(
        metadata=metadata,
        source_file=file_path.name,
        body=body,
    )