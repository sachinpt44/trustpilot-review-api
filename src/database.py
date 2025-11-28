"""
Database Connection Module
===========================

This module sets up the database connection using SQLAlchemy 2.0's async
pattern. While SQLite is used for this PoC, the same code structure works
with PostgreSQL by simply changing the connection string.

Key Design Decisions:
1. Async sessions - Allows non-blocking database operations, important for
   API responsiveness under load
2. Session dependency injection - Each request gets its own session,
   ensuring proper transaction isolation
3. Connection pooling - Managed by SQLAlchemy for production databases

For production migration to PostgreSQL:
- Change DATABASE_URL to: postgresql+asyncpg://user:pass@host/db
- Add asyncpg to requirements.txt
- Connection pooling is automatically configured
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from src.config import get_settings


settings = get_settings()

# Convert sync SQLite URL to async format
# SQLite: sqlite:/// -> sqlite+aiosqlite:///
# PostgreSQL would use asyncpg driver instead
database_url = settings.database_url
if database_url.startswith("sqlite:///"):
    database_url = database_url.replace("sqlite:///", "sqlite+aiosqlite:///")


# Create async engine with appropriate settings
# echo=True logs all SQL queries - helpful for debugging, disable in production
engine = create_async_engine(
    database_url,
    echo=settings.debug,  # Log SQL queries only in debug mode
    future=True,
)

# Session factory for creating database sessions
# expire_on_commit=False keeps objects usable after commit
# (important when returning data from service layer)
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy ORM models.
    
    All models inherit from this class, which provides:
    - Table metadata management
    - Common query patterns (via SQLAlchemy 2.0 style)
    - Automatic table creation with Base.metadata.create_all()
    """
    pass


async def get_db() -> AsyncSession:
    """
    Dependency that provides a database session for each request.
    
    This is used with FastAPI's Depends() to inject a session into
    route handlers. The session is automatically closed after the
    request completes.
    
    Usage in routes:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            # Use db session here
            pass
    
    Yields:
        AsyncSession: An async SQLAlchemy session
    """
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def create_tables():
    """
    Create all database tables defined in our models.
    
    Called once during application startup. In production, you'd
    typically use Alembic migrations instead for version control
    of schema changes.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_tables():
    """
    Drop all tables - useful for testing and development.
    
    WARNING: Never call this in production!
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
