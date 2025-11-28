"""
Pytest Configuration
=====================

This file configures pytest fixtures used across all test files.
Fixtures provide:
- Test database setup/teardown
- Test client for API testing
- Sample data for consistent testing

Testing Strategy:
- Use in-memory SQLite for fast, isolated tests
- Each test gets a fresh database
- Tests are completely independent
"""

import asyncio
from datetime import datetime
from typing import AsyncGenerator, Generator
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database import Base, get_db
from src.main import app
from src.models import Business, User, Review


# Test database URL - in-memory SQLite for speed and isolation
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """
    Create an event loop for async tests.
    
    Using session scope so we don't create a new loop for every test,
    which would cause issues with database connections.
    """
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def test_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Create a fresh test database for each test.
    
    This fixture:
    1. Creates an in-memory SQLite database
    2. Creates all tables
    3. Yields a session for the test to use
    4. Cleans up after the test
    """
    # Create async engine with in-memory database
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Create session
    async_session = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    async with async_session() as session:
        yield session
    
    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture
async def client(test_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Create a test client with database dependency override.
    
    This fixture:
    1. Overrides the database dependency to use our test database
    2. Creates an async HTTP client for testing endpoints
    3. Cleans up after the test
    """
    # Override the database dependency
    async def override_get_db():
        yield test_db
    
    app.dependency_overrides[get_db] = override_get_db
    
    # Create async client
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    
    # Clear overrides
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def sample_data(test_db: AsyncSession) -> dict:
    """
    Create sample data for testing.
    
    This fixture populates the test database with known data
    that tests can assert against.
    
    Returns:
        Dictionary with IDs of created entities for easy reference
    """
    # Create businesses
    business1 = Business(
        id="b1111111-1111-1111-1111-111111111111",
        name="Test Business One"
    )
    business2 = Business(
        id="b2222222-2222-2222-2222-222222222222",
        name="Test Business Two"
    )
    
    # Create users
    user1 = User(
        id="u1111111-1111-1111-1111-111111111111",
        name="Test User One",
        email="testuser1@example.com",
        country="United Kingdom"
    )
    user2 = User(
        id="u2222222-2222-2222-2222-222222222222",
        name="Test User Two",
        email="testuser2@example.com",
        country="Germany"
    )
    
    # Create reviews
    review1 = Review(
        id="r1111111-1111-1111-1111-111111111111",
        business_id=business1.id,
        reviewer_id=user1.id,
        title="Great Service!",
        rating=5,
        content="Absolutely wonderful experience.",
        ip_address="192.168.1.1",
        review_date=datetime(2024, 1, 15, 10, 30, 0)
    )
    review2 = Review(
        id="r2222222-2222-2222-2222-222222222222",
        business_id=business1.id,
        reviewer_id=user2.id,
        title="Could Be Better",
        rating=3,
        content="Average experience, nothing special.",
        ip_address="192.168.1.2",
        review_date=datetime(2024, 2, 20, 14, 45, 0)
    )
    review3 = Review(
        id="r3333333-3333-3333-3333-333333333333",
        business_id=business2.id,
        reviewer_id=user1.id,
        title="Excellent!",
        rating=4,
        content="Really good product.",
        ip_address="192.168.1.1",
        review_date=datetime(2024, 3, 10, 9, 15, 0)
    )
    
    # Add all to session
    test_db.add_all([business1, business2, user1, user2, review1, review2, review3])
    await test_db.commit()
    
    return {
        "business1_id": business1.id,
        "business2_id": business2.id,
        "user1_id": user1.id,
        "user2_id": user2.id,
        "review1_id": review1.id,
        "review2_id": review2.id,
        "review3_id": review3.id,
    }
