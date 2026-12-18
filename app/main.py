import os
from fastapi import FastAPI
from app.routers import (
    system,
    customers,
    products,
    analytics,
    auth,
    llm_router,
    proposals,
)
from contextlib import asynccontextmanager
from app.services.llm.openai_provider import OpenAIProvider
import logging
from app.services.rag.embedding_service import (
    EmbeddingService,
)
from langgraph.checkpoint.postgres.aio import (
    AsyncPostgresSaver,
)
from app.database import engine
import os

from langgraph.checkpoint.memory import InMemorySaver

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

@asynccontextmanager
async def lifespan(app: FastAPI):

    provider = OpenAIProvider()

    app.state.llm_provider = provider

    app.state.embedding_service = EmbeddingService(
        client=provider.client
    )

    try:

        # Automated testing environment.
        if os.getenv("APP_ENV") == "test":

            app.state.checkpointer = InMemorySaver()

            yield
            return

        # Development and production environment.
        checkpoint_db_url = (
            engine.url
            .set(drivername="postgresql")
            .render_as_string(hide_password=False)
        )

        async with AsyncPostgresSaver.from_conn_string(
            checkpoint_db_url
        ) as checkpointer:

            await checkpointer.setup()

            app.state.checkpointer = checkpointer

            yield

    finally:

        await provider.close()

app = FastAPI(
    title="NexusFlow",
    lifespan=lifespan,
    description="Backend for our enterprise AI assistant",
    version="1.0.0"
)

app.include_router(llm_router.router)
app.include_router(system.router)
app.include_router(customers.router)
app.include_router(products.router)
app.include_router(analytics.router)
app.include_router(auth.router)
app.include_router(proposals.router)



