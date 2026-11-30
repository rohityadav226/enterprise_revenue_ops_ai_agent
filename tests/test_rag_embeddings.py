from types import SimpleNamespace

import pytest

from app.services.rag.embedding_service import (
    EmbeddingService,
)

from app.services.rag.constants import (
    EMBEDDING_DIMENSIONS,
)


class FakeEmbeddingsAPI:

    def __init__(self, response):
        self.response = response
        self.calls = []

    async def create(self, **kwargs):

        self.calls.append(kwargs)

        return self.response


def make_vector(value, dimensions=EMBEDDING_DIMENSIONS):

    return [float(value)] * dimensions


@pytest.mark.asyncio
async def test_embed_texts_returns_correct_vectors():

    response = SimpleNamespace(
        data=[
            SimpleNamespace(
                index=1,
                embedding=make_vector(2),
            ),
            SimpleNamespace(
                index=0,
                embedding=make_vector(1),
            ),
        ],
        usage=SimpleNamespace(
            prompt_tokens=25,
        ),
    )

    api = FakeEmbeddingsAPI(response)

    client = SimpleNamespace(
        embeddings=api
    )

    service = EmbeddingService(client)

    result = await service.embed_texts([
        "Sales policy",
        "Discount policy",
    ])

    assert len(result.embeddings) == 2

    assert result.embeddings[0][0] == 1.0
    assert result.embeddings[1][0] == 2.0

    assert len(result.embeddings[0]) == EMBEDDING_DIMENSIONS

    assert result.model == "text-embedding-3-small"

    assert result.dimensions == EMBEDDING_DIMENSIONS

    assert result.input_tokens == 25

    request = api.calls[0]

    assert request["input"] == [
        "Sales policy",
        "Discount policy",
    ]

    assert request["dimensions"] == EMBEDDING_DIMENSIONS


@pytest.mark.asyncio
async def test_embedding_service_rejects_wrong_dimensions():

    response = SimpleNamespace(
        data=[
            SimpleNamespace(
                index=0,
                embedding=[0.1, 0.2, 0.3],
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=5,
        ),
    )

    client = SimpleNamespace(
        embeddings=FakeEmbeddingsAPI(response)
    )

    service = EmbeddingService(client)

    with pytest.raises(
        ValueError,
        match="Unexpected embedding dimensions",
    ):

        await service.embed_texts([
            "Test document"
        ])


@pytest.mark.asyncio
async def test_embedding_service_rejects_empty_input():

    client = SimpleNamespace(
        embeddings=FakeEmbeddingsAPI(None)
    )

    service = EmbeddingService(client)

    with pytest.raises(
        ValueError,
        match="empty batch",
    ):

        await service.embed_texts([])


@pytest.mark.asyncio
async def test_embedding_service_rejects_non_finite_values():

    vector = make_vector(0.1)

    vector[0] = float("nan")

    response = SimpleNamespace(
        data=[
            SimpleNamespace(
                index=0,
                embedding=vector,
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=5,
        ),
    )

    client = SimpleNamespace(
        embeddings=FakeEmbeddingsAPI(response)
    )

    service = EmbeddingService(client)

    with pytest.raises(
        ValueError,
        match="NaN or infinite",
    ):

        await service.embed_texts([
            "Test document"
        ])