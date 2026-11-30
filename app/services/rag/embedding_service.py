import math

from dataclasses import dataclass
from typing import Any

from app.services.rag.constants import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSIONS,
)


@dataclass(frozen=True)
class EmbeddingBatchResult:

    embeddings: list[list[float]]

    model: str

    dimensions: int

    input_tokens: int


class EmbeddingService:

    def __init__(
        self,
        client: Any,
    ):

        self.client = client

        self.model = EMBEDDING_MODEL

        self.dimensions = EMBEDDING_DIMENSIONS

    async def embed_texts(
        self,
        texts: list[str],
    ) -> EmbeddingBatchResult:
        """
        Generate embeddings for a batch of text inputs.

        Each text receives one vector with the configured
        number of dimensions.
        """

        if not texts:
            raise ValueError(
                "Cannot generate embeddings for an empty batch."
            )

        if any(
            not isinstance(text, str) or not text.strip()
            for text in texts
        ):
            raise ValueError(
                "All embedding inputs must be non-empty strings."
            )

        response = await self.client.embeddings.create(
            model=self.model,
            input=texts,
            dimensions=self.dimensions,
            encoding_format="float",
        )

        # Place embeddings in their original input order.
        embeddings = [None] * len(texts)

        for item in response.data:

            index = item.index

            if index < 0 or index >= len(texts):
                raise ValueError(
                    f"Unexpected embedding response index: {index}"
                )

            vector = [
                float(value)
                for value in item.embedding
            ]

            if len(vector) != self.dimensions:
                raise ValueError(
                    "Unexpected embedding dimensions. "
                    f"Expected {self.dimensions}, "
                    f"received {len(vector)}."
                )

            if not all(
                math.isfinite(value)
                for value in vector
            ):
                raise ValueError(
                    "Embedding contains NaN or infinite values."
                )

            embeddings[index] = vector

        if any(
            embedding is None
            for embedding in embeddings
        ):
            raise ValueError(
                "The embedding response did not contain "
                "a vector for every input."
            )

        usage = getattr(
            response,
            "usage",
            None,
        )

        input_tokens = (
            usage.prompt_tokens
            if usage is not None
            else 0
        )

        return EmbeddingBatchResult(
            embeddings=embeddings,
            model=self.model,
            dimensions=self.dimensions,
            input_tokens=input_tokens,
        )