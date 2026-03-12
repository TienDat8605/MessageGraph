from qdrant_client import AsyncQdrantClient
from app.config import get_settings

client: AsyncQdrantClient | None = None


async def init_qdrant() -> None:
    """Initialize the async Qdrant client."""
    global client
    settings = get_settings()
    client = AsyncQdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT,
    )


async def close_qdrant() -> None:
    """Close the Qdrant client."""
    global client
    if client:
        await client.close()
        client = None


def get_qdrant_client() -> AsyncQdrantClient:
    """Get the Qdrant client instance."""
    if client is None:
        raise RuntimeError("Qdrant not initialized. Call init_qdrant() first.")
    return client
