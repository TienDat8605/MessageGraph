from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import (
    init_postgres, init_postgres_schema, close_postgres,
    init_neo4j, close_neo4j,
    init_qdrant, close_qdrant,
)
from app.services import close_ollama_service
from app.db.neo4j_schema import init_neo4j_schema
from app.db.qdrant_setup import init_qdrant_collection
from app.api.routes import sessions, chat, knowledge


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and teardown database connections."""
    # Startup
    await init_postgres()
    await init_postgres_schema()
    await init_neo4j()
    await init_qdrant()

    # Apply schemas
    from app.db import get_neo4j_driver, get_qdrant_client
    await init_neo4j_schema(get_neo4j_driver())
    await init_qdrant_collection(get_qdrant_client())

    yield

    # Shutdown
    await close_ollama_service()
    await close_qdrant()
    await close_neo4j()
    await close_postgres()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="GraphRAG API",
        description="Local-first GraphRAG system with knowledge graph enriched conversations",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    app.include_router(sessions.router, prefix="/api/sessions", tags=["sessions"])
    app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
    app.include_router(knowledge.router, prefix="/api/knowledge", tags=["knowledge"])

    @app.get("/health")
    async def health_check():
        return {"status": "ok"}

    return app


app = create_app()
