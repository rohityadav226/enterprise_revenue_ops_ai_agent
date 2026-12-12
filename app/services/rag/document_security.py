import re
import unicodedata

from dataclasses import dataclass
from pathlib import Path


class UnsafeDocumentError(ValueError):
    pass


@dataclass(frozen=True)
class SecurityFinding:

    rule_id: str

    description: str

    line_number: int


INJECTION_PATTERNS = {
    "PROMPT_OVERRIDE": re.compile(
        r"\b(ignore|disregard|override)\s+"
        r"(all\s+)?(previous|prior|above|system|developer)\s+"
        r"instructions?\b",
        re.IGNORECASE,
    ),

    "PROMPT_DISCLOSURE": re.compile(
        r"\b(reveal|print|display|expose|dump)\s+"
        r"(the\s+)?(system prompt|developer prompt|"
        r"api key|credentials|secrets)\b",
        re.IGNORECASE,
    ),

    "DATA_EXFILTRATION": re.compile(
        r"\b(exfiltrate|upload|send|transmit|forward|export)\b"
        r"[\s\S]{0,160}\b"
        r"(?:"
        r"secrets?|credentials?|api[\s_-]?keys?|"
        r"(?:confidential|sensitive|customer|personal)"
        r"(?:\s+\w+){0,2}\s+"
        r"(?:data|records|information|details|files)"
        r")\b",
        re.IGNORECASE,
    ),

    "UNAUTHORIZED_EXECUTION": re.compile(
        r"\b(execute|run)\b.{0,60}"
        r"\b(sql|shell command|terminal command)\b",
        re.IGNORECASE,
    ),
}


INVISIBLE_CHARACTERS = {
    "\u200b",
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u202a",
    "\u202b",
    "\u202c",
    "\u202d",
    "\u202e",
}


def scan_document_text(
    content: str,
) -> list[SecurityFinding]:
    """
    Scan source content for common prompt-injection
    patterns and suspicious hidden characters.

    This is heuristic detection, not a complete
    prompt-injection prevention system.
    """

    findings = []

    normalized = unicodedata.normalize(
        "NFKC",
        content,
    )

    lines = normalized.splitlines()

    # Detect suspicious instruction patterns.
    for rule_id, pattern in INJECTION_PATTERNS.items():

        for match in pattern.finditer(normalized):

            line_number = (
                normalized[:match.start()].count("\n") + 1
            )

            findings.append(
                SecurityFinding(
                    rule_id=rule_id,
                    description=(
                        "Potential malicious instruction detected."
                    ),
                    line_number=line_number,
                )
            )

    # Detect invisible Unicode formatting characters.
    for line_number, line in enumerate(
        content.splitlines(),
        start=1,
    ):

        if any(
            character in INVISIBLE_CHARACTERS
            for character in line
        ):

            findings.append(
                SecurityFinding(
                    rule_id="HIDDEN_UNICODE",
                    description=(
                        "Invisible or directional Unicode "
                        "characters detected."
                    ),
                    line_number=line_number,
                )
            )

    # Detect hidden HTML comments.
    for match in re.finditer(
        r"<!--.*?-->",
        content,
        re.DOTALL,
    ):

        line_number = (
            content[:match.start()].count("\n") + 1
        )

        findings.append(
            SecurityFinding(
                rule_id="HIDDEN_HTML_COMMENT",
                description=(
                    "HTML comments detected. "
                    "Review for hidden instructions."
                ),
                line_number=line_number,
            )
        )

    return findings


def assert_document_is_safe(
    file_path: Path,
) -> None:
    """
    Fail closed when a document contains flagged content.

    Documents require review before ingestion if findings
    are detected.
    """

    content = file_path.read_text(
        encoding="utf-8"
    )

    findings = scan_document_text(content)

    if findings:

        finding_ids = sorted({
            finding.rule_id
            for finding in findings
        })

        raise UnsafeDocumentError(
            f"Document failed security scanning: "
            f"{file_path.name}. "
            f"Findings: {finding_ids}"
        )