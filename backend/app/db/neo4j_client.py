from neo4j import AsyncGraphDatabase, AsyncDriver
from app.config import get_settings

driver: AsyncDriver | None = None


async def init_neo4j() -> None:
    """Initialize the async Neo4j driver."""
    global driver
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )
    # Verify connectivity
    await driver.verify_connectivity()


async def close_neo4j() -> None:
    """Close the Neo4j driver."""
    global driver
    if driver:
        await driver.close()


def get_neo4j_driver() -> AsyncDriver:
    """Get the Neo4j driver instance."""
    if driver is None:
        raise RuntimeError("Neo4j not initialized. Call init_neo4j() first.")
    return driver
