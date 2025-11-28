"""
User Endpoint Tests
====================

This module contains tests for all user-related API endpoints.

Test Coverage:
- GET /api/v1/users/{user_id}
- GET /api/v1/users/search/email/{email}

PII Testing Considerations:
- Verify that PII fields are returned correctly
- Ensure non-existent users don't leak information
- Test edge cases around email handling
"""

import csv
import io
import pytest
from httpx import AsyncClient


class TestGetUserInfo:
    """
    Test suite for GET /api/v1/users/{user_id}
    """
    
    @pytest.mark.asyncio
    async def test_get_existing_user(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test retrieving information for an existing user.
        
        This is a common Legal request: "Give me account info for user Z"
        """
        user_id = sample_data["user1_id"]
        
        response = await client.get(f"/api/v1/users/{user_id}")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        rows = list(csv_reader)
        
        # Should return exactly one row for one user
        assert len(rows) == 1
        
        # Verify expected columns
        expected_columns = ["user_id", "name", "email", "country", "total_reviews", "avg_rating"]
        for col in expected_columns:
            assert col in csv_reader.fieldnames
    
    @pytest.mark.asyncio
    async def test_user_info_contains_correct_data(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that user info contains the correct data.
        """
        user_id = sample_data["user1_id"]
        
        response = await client.get(f"/api/v1/users/{user_id}")
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        row = next(csv_reader)
        
        # Verify user data
        assert row["user_id"] == user_id
        assert row["name"] == "Test User One"
        assert row["email"] == "testuser1@example.com"
        assert row["country"] == "United Kingdom"
    
    @pytest.mark.asyncio
    async def test_user_stats_are_calculated(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that review statistics are calculated correctly.
        
        User 1 in our sample data has 2 reviews with ratings 5 and 4.
        """
        user_id = sample_data["user1_id"]
        
        response = await client.get(f"/api/v1/users/{user_id}")
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        row = next(csv_reader)
        
        # User 1 has 2 reviews
        assert int(row["total_reviews"]) == 2
        
        # Average of 5 and 4 is 4.5
        avg_rating = float(row["avg_rating"])
        assert avg_rating == 4.5
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_user(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that requesting a non-existent user returns 404.
        
        Important: The error message should not leak information about
        whether the user exists or not (security consideration).
        """
        fake_id = "00000000-0000-0000-0000-000000000000"
        
        response = await client.get(f"/api/v1/users/{fake_id}")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
    
    @pytest.mark.asyncio
    async def test_user_with_no_reviews(
        self, client: AsyncClient, test_db, sample_data: dict
    ):
        """
        Test that a user with no reviews shows zero stats.
        
        This tests edge case handling - new users might have accounts
        but no reviews yet.
        """
        from src.models import User
        
        # Create a user with no reviews
        new_user = User(
            id="u0000000-0000-0000-0000-000000000000",
            name="No Reviews User",
            email="noreviews@example.com",
            country="France"
        )
        test_db.add(new_user)
        await test_db.commit()
        
        response = await client.get(f"/api/v1/users/{new_user.id}")
        
        assert response.status_code == 200
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        row = next(csv_reader)
        
        assert int(row["total_reviews"]) == 0
        # Avg rating of 0 reviews should be 0
        assert float(row["avg_rating"]) == 0.0


class TestFindUserByEmail:
    """
    Test suite for GET /api/v1/users/search/email/{email}
    """
    
    @pytest.mark.asyncio
    async def test_find_user_by_valid_email(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test finding a user by their email address.
        
        This is useful when Legal has an email but not the user ID.
        """
        email = "testuser1@example.com"
        
        response = await client.get(f"/api/v1/users/search/email/{email}")
        
        assert response.status_code == 200
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        row = next(csv_reader)
        
        # Should find the correct user
        assert row["email"] == email
        assert row["name"] == "Test User One"
    
    @pytest.mark.asyncio
    async def test_find_user_by_nonexistent_email(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that searching for a non-existent email returns 404.
        """
        email = "nonexistent@example.com"
        
        response = await client.get(f"/api/v1/users/search/email/{email}")
        
        assert response.status_code == 404


class TestRootEndpoint:
    """
    Test the root endpoint and basic API structure.
    """
    
    @pytest.mark.asyncio
    async def test_root_endpoint(self, client: AsyncClient, sample_data: dict):
        """
        Test that the root endpoint provides helpful information.
        """
        response = await client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "docs" in data
        assert data["docs"] == "/docs"
