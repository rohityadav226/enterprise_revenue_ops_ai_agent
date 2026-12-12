import pytest

from app.services.rag.access_control import (
    create_document_access_context,
    DocumentAccessDenied,
)


def test_access_context_accepts_multiple_roles():

    context = create_document_access_context(
        subject_id=102,
        role_names=[
            "sales_manager",
            "revops_analyst",
        ],
    )

    assert context.subject_id == "102"

    assert context.roles == frozenset({
        "sales_manager",
        "revops_analyst",
    })


def test_access_context_normalizes_role_names():

    context = create_document_access_context(
        subject_id=102,
        role_names=[
            " Sales_Manager ",
            "REVOPS_ANALYST",
        ],
    )

    assert context.roles == frozenset({
        "sales_manager",
        "revops_analyst",
    })


def test_access_context_rejects_empty_roles():

    with pytest.raises(
        DocumentAccessDenied,
        match="no authorized document roles",
    ):

        create_document_access_context(
            subject_id=102,
            role_names=[],
        )


def test_access_context_rejects_missing_identity():

    with pytest.raises(
        DocumentAccessDenied,
        match="identity is required",
    ):

        create_document_access_context(
            subject_id="",
            role_names=["admin"],
        )


def test_access_context_rejects_string_instead_of_role_list():

    with pytest.raises(
        DocumentAccessDenied,
        match="iterable of role names",
    ):

        create_document_access_context(
            subject_id=102,
            role_names="admin",
        )