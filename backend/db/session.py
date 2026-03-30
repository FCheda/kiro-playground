from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


def async_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Return an AsyncSession maker bound to the given engine."""
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_db_session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Async generator yielding an AsyncSession — for FastAPI dependency injection."""
    factory = async_session_factory(engine)
    async with factory() as session:
        yield session
