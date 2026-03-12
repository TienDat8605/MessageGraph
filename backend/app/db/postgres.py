from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.config import get_settings
from app.models import Base

engine = None
async_session_factory = None


async def init_postgres() -> None:
    """Initialize the async PostgreSQL engine and session factory."""
    global engine, async_session_factory
    settings = get_settings()
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.APP_ENV == "development",
        pool_size=5,
        max_overflow=10,
    )
    async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_postgres_schema() -> None:
    """Create application tables when the database is empty."""
    if engine is None:
        raise RuntimeError("Database engine not initialized. Call init_postgres() first.")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_postgres() -> None:
    """Dispose of the PostgreSQL engine."""
    global engine
    if engine:
        await engine.dispose()


async def get_db() -> AsyncSession:
    """FastAPI dependency that yields an async database session."""
    if async_session_factory is None:
        raise RuntimeError("Database not initialized. Call init_postgres() first.")
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
