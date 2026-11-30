import hashlib
import re

from dataclasses import dataclass

from app.services.rag.document_parser import ParsedDocument


@dataclass(frozen=True)
class DocumentChunk:

    chunk_id: str

    document_id: str
    document_title: str
    document_type: str
    version: str
    effective_date: str
    owner: str

    classification: str
    allowed_roles: list[str]
    tags: list[str]

    source_file: str
    section_path: str

    chunk_index: int
    chunk_count: int

    content: str
    body_char_count: int
    content_hash: str


def _extract_sections(markdown: str):
    """
    Split Markdown into sections using heading hierarchy.

    Paragraphs, tables and lists remain grouped as blocks.
    """

    sections = []

    headings = []
    blocks = []
    current_block = []

    inside_code_block = False

    def flush_block():

        nonlocal current_block

        if current_block:

            text = "\n".join(
                current_block
            ).strip()

            if text:
                blocks.append(text)

            current_block = []

    def flush_section():

        nonlocal blocks

        if blocks:

            section_path = (
                " > ".join(headings)
                if headings
                else "Introduction"
            )

            sections.append(
                (section_path, blocks)
            )

            blocks = []

    for line in markdown.splitlines():

        stripped = line.strip()

        # Do not interpret headings inside code blocks.
        if stripped.startswith(("```", "~~~")):

            current_block.append(line)
            inside_code_block = not inside_code_block
            continue

        heading_match = None

        if not inside_code_block:

            heading_match = re.match(
                r"^(#{1,6})\s+(.+?)\s*#*\s*$",
                line
            )

        if heading_match:

            flush_block()
            flush_section()

            level = len(
                heading_match.group(1)
            )

            heading_text = heading_match.group(2).strip()

            headings = headings[:level - 1]

            headings.append(
                heading_text
            )

        elif not stripped:

            flush_block()

        else:

            current_block.append(line)

    flush_block()
    flush_section()

    return sections


def _split_words(
    text: str,
    max_chars: int,
) -> list[str]:
    """
    Split oversized text by words.

    A single token longer than max_chars
    is hard-split as a last resort.
    """

    words = text.split()

    parts = []
    current = []

    for word in words:

        if len(word) > max_chars:

            if current:

                parts.append(
                    " ".join(current)
                )

                current = []

            for index in range(0, len(word), max_chars):

                parts.append(
                    word[index:index + max_chars]
                )

            continue

        candidate = " ".join(
            current + [word]
        )

        if current and len(candidate) > max_chars:

            parts.append(
                " ".join(current)
            )

            current = [word]

        else:

            current.append(word)

    if current:

        parts.append(
            " ".join(current)
        )

    return parts


def _split_plain_text(
    text: str,
    max_chars: int,
) -> list[str]:
    """
    Prefer sentence boundaries before splitting by words.
    """

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text.strip()
    )

    parts = []
    current = ""

    for sentence in sentences:

        if len(sentence) > max_chars:

            fragments = _split_words(
                sentence,
                max_chars
            )

        else:

            fragments = [sentence]

        for fragment in fragments:

            candidate = (
                f"{current} {fragment}".strip()
            )

            if current and len(candidate) > max_chars:

                parts.append(current)
                current = fragment

            else:

                current = candidate

    if current:

        parts.append(current)

    return parts


def _split_block(
    block: str,
    max_chars: int,
) -> list[str]:
    """
    Split large blocks while preserving lines where possible.
    """

    if len(block) <= max_chars:
        return [block]

    lines = block.splitlines()

    if len(lines) == 1:

        return _split_plain_text(
            block,
            max_chars
        )

    fragments = []
    current = []

    for line in lines:

        line_parts = (
            _split_plain_text(line, max_chars)
            if len(line) > max_chars
            else [line]
        )

        for part in line_parts:

            candidate = "\n".join(
                current + [part]
            )

            if current and len(candidate) > max_chars:

                fragments.append(
                    "\n".join(current)
                )

                current = [part]

            else:

                current.append(part)

    if current:

        fragments.append(
            "\n".join(current)
        )

    return fragments


def _tail_by_words(
    text: str,
    max_chars: int,
) -> str:
    """
    Return the final words from a chunk
    without cutting words in half.
    """

    if max_chars <= 0:
        return ""

    words = text.split()

    selected = []

    for word in reversed(words):

        candidate = " ".join(
            [word] + selected
        )

        if len(candidate) > max_chars:
            break

        selected.insert(0, word)

    return " ".join(selected)


def _chunk_section(
    blocks: list[str],
    max_chars: int,
    overlap_chars: int,
) -> list[str]:
    """
    Build chunks for one Markdown section.

    Overlap is applied only within this section.
    """

    fragments = []

    # Reserve space for overlap in subsequent chunks.
    fragment_limit = max_chars

    if overlap_chars > 0:

        fragment_limit = (
            max_chars - overlap_chars - 2
        )

        if fragment_limit <= 0:
            raise ValueError(
                "max_chars must exceed overlap_chars by at least 3."
            )

    for block in blocks:

        fragments.extend(
            _split_block(
                block,
                fragment_limit
            )
        )

    chunks = []
    current_parts = []

    for fragment in fragments:

        if not current_parts:

            current_parts = [fragment]
            continue

        candidate = "\n\n".join(
            current_parts + [fragment]
        )

        if len(candidate) <= max_chars:

            current_parts.append(fragment)
            continue

        # Finalize previous chunk.
        previous_chunk = "\n\n".join(
            current_parts
        )

        chunks.append(
            previous_chunk
        )

        # Calculate a safe overlap budget.
        available_chars = max(
            0,
            max_chars - len(fragment) - 2
        )

        overlap_budget = min(
            overlap_chars,
            available_chars
        )

        overlap = _tail_by_words(
            previous_chunk,
            overlap_budget
        )

        current_parts = (
            [overlap, fragment]
            if overlap
            else [fragment]
        )

    if current_parts:

        chunks.append(
            "\n\n".join(current_parts)
        )

    return chunks


def chunk_markdown(
    document: ParsedDocument,
    max_chars: int = 1800,
    overlap_chars: int = 200,
) -> list[DocumentChunk]:
    """
    Convert one parsed Markdown document into
    metadata-rich, overlapping chunks.
    """

    if max_chars <= 0:
        raise ValueError(
            "max_chars must be positive."
        )

    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be between zero and max_chars."
        )

    sections = _extract_sections(
        document.body
    )

    chunk_data = []

    for section_path, blocks in sections:

        section_chunks = _chunk_section(
            blocks=blocks,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )

        for content in section_chunks:

            chunk_data.append({
                "section_path": section_path,
                "body": content,
            })

    if not chunk_data:
        raise ValueError(
            f"No chunks generated for {document.source_file}"
        )

    total_chunks = len(chunk_data)

    metadata = document.metadata

    output = []

    for index, item in enumerate(chunk_data, start=1):

        section_path = item["section_path"]
        body = item["body"]

        # Add source context to the embedding text.
        content = (
            f"Document: {metadata.title}\n"
            f"Section: {section_path}\n\n"
            f"{body}"
        )

        content_hash = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        output.append(
            DocumentChunk(
                chunk_id=(
                    f"{metadata.document_id}:"
                    f"v{metadata.version}:"
                    f"chunk-{index:04d}"
                ),

                document_id=metadata.document_id,
                document_title=metadata.title,
                document_type=metadata.document_type,
                version=metadata.version,
                effective_date=metadata.effective_date.isoformat(),
                owner=metadata.owner,

                classification=metadata.classification,
                allowed_roles=metadata.allowed_roles,
                tags=metadata.tags,

                source_file=document.source_file,
                section_path=section_path,

                chunk_index=index,
                chunk_count=total_chunks,

                content=content,
                body_char_count=len(body),
                content_hash=content_hash,
            )
        )

    return output