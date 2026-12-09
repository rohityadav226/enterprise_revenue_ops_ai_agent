import os


EMBEDDING_MODEL = os.getenv(
    "OPENAI_EMBEDDING_MODEL",
    "text-embedding-3-small",
)

# This must match the PostgreSQL VECTOR column.
EMBEDDING_DIMENSIONS = 1536

EMBEDDING_BATCH_SIZE = 32

DEFAULT_TOP_K = 5

MAX_TOP_K = 20