from dataclasses import dataclass
from collections.abc import Iterable


class DocumentAccessDenied(PermissionError):
    pass


@dataclass(frozen=True)
class DocumentAccessContext:

    subject_id: str

    roles: frozenset[str]


def create_document_access_context(
    subject_id: str | int,
    role_names: Iterable[str],
) -> DocumentAccessContext:
    """
    Construct document access context from trusted
    authenticated-user information.

    Never construct this from user request parameters
    or LLM-generated values.
    """

    if subject_id is None or not str(subject_id).strip():
        raise DocumentAccessDenied(
            "Authenticated user identity is required."
        )

    if isinstance(role_names, str):
        raise DocumentAccessDenied(
            "Roles must be supplied as an iterable of role names."
        )

    roles = frozenset(
        role.strip().lower()
        for role in role_names
        if isinstance(role, str) and role.strip()
    )

    if not roles:
        raise DocumentAccessDenied(
            "User has no authorized document roles."
        )

    return DocumentAccessContext(
        subject_id=str(subject_id),
        roles=roles,
    )