"""
Review Endpoint Tests
======================

This module contains tests for all review-related API endpoints.

Test Coverage:
- GET /api/v1/reviews/business/{business_id}
- GET /api/v1/reviews/user/{user_id}
- GET /api/v1/reviews/businesses

Testing Approach:
- Use pytest-asyncio for async test support
- Each test is independent (fresh database)
- Test both success cases and error cases
- Verify CSV format and content
"""

import csv
import io
import pytest
from httpx import AsyncClient


class TestGetReviewsByBusiness:
    """
    Test suite for GET /api/v1/reviews/business/{business_id}
    """
    
    @pytest.mark.asyncio
    async def test_get_reviews_for_existing_business(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that we can retrieve reviews for a business that exists.
        
        Expected behaviour:
        - Returns 200 status
        - Response is CSV format
        - Contains expected review data
        """
        business_id = sample_data["business1_id"]
        
        response = await client.get(f"/api/v1/reviews/business/{business_id}")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert "attachment" in response.headers.get("content-disposition", "")
        
        # Parse CSV and verify content
        csv_reader = csv.DictReader(io.StringIO(response.text))
        rows = list(csv_reader)
        
        # Business 1 has 2 reviews in our sample data
        assert len(rows) == 2
        
        # Verify headers are present
        assert "review_id" in csv_reader.fieldnames
        assert "title" in csv_reader.fieldnames
        assert "rating" in csv_reader.fieldnames
        assert "reviewer_name" in csv_reader.fieldnames
    
    @pytest.mark.asyncio
    async def test_reviews_contain_correct_data(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that the CSV contains the actual review data.
        """
        business_id = sample_data["business1_id"]
        
        response = await client.get(f"/api/v1/reviews/business/{business_id}")
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        rows = list(csv_reader)
        
        # Find our known review
        titles = [row["title"] for row in rows]
        assert "Great Service!" in titles
        assert "Could Be Better" in titles
        
        # Verify ratings are present and valid
        ratings = [int(row["rating"]) for row in rows]
        assert 5 in ratings
        assert 3 in ratings
    
    @pytest.mark.asyncio
    async def test_get_reviews_for_nonexistent_business(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that requesting reviews for a non-existent business returns 404.
        """
        fake_id = "00000000-0000-0000-0000-000000000000"
        
        response = await client.get(f"/api/v1/reviews/business/{fake_id}")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
    
    @pytest.mark.asyncio
    async def test_csv_filename_contains_business_name(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that the downloaded filename is descriptive.
        """
        business_id = sample_data["business1_id"]
        
        response = await client.get(f"/api/v1/reviews/business/{business_id}")
        
        disposition = response.headers.get("content-disposition", "")
        # Filename should contain sanitised business name
        assert "Test_Business_One" in disposition or "reviews_" in disposition


class TestGetReviewsByUser:
    """
    Test suite for GET /api/v1/reviews/user/{user_id}
    """
    
    @pytest.mark.asyncio
    async def test_get_reviews_for_existing_user(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that we can retrieve reviews by a user that exists.
        """
        user_id = sample_data["user1_id"]
        
        response = await client.get(f"/api/v1/reviews/user/{user_id}")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        rows = list(csv_reader)
        
        # User 1 has 2 reviews in our sample data
        assert len(rows) == 2
        
        # Verify business_name is included (since we're querying by user)
        assert "business_name" in csv_reader.fieldnames
    
    @pytest.mark.asyncio
    async def test_reviews_include_business_names(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that reviews include the business names they were left for.
        """
        user_id = sample_data["user1_id"]
        
        response = await client.get(f"/api/v1/reviews/user/{user_id}")
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        rows = list(csv_reader)
        
        business_names = [row["business_name"] for row in rows]
        assert "Test Business One" in business_names
        assert "Test Business Two" in business_names
    
    @pytest.mark.asyncio
    async def test_get_reviews_for_user_with_no_reviews(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that requesting reviews for a user with no reviews returns 404.
        
        Note: In our implementation, we return 404 if no reviews found.
        An alternative would be to return an empty CSV.
        """
        fake_id = "00000000-0000-0000-0000-000000000000"
        
        response = await client.get(f"/api/v1/reviews/user/{fake_id}")
        
        assert response.status_code == 404


class TestListBusinesses:
    """
    Test suite for GET /api/v1/reviews/businesses
    """
    
    @pytest.mark.asyncio
    async def test_list_all_businesses(
        self, client: AsyncClient, sample_data: dict
    ):
        """
        Test that we can list all businesses.
        """
        response = await client.get("/api/v1/reviews/businesses")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        
        csv_reader = csv.DictReader(io.StringIO(response.text))
        rows = list(csv_reader)
        
        # We have 2 businesses in sample data
        assert len(rows) == 2
        
        # Verify structure
        assert "business_id" in csv_reader.fieldnames
        assert "business_name" in csv_reader.fieldnames
        
        # Verify content
        names = [row["business_name"] for row in rows]
        assert "Test Business One" in names
        assert "Test Business Two" in names


class TestHealthEndpoint:
    """
    Test the health check endpoint.
    """
    
    @pytest.mark.asyncio
    async def test_health_check(self, client: AsyncClient, sample_data: dict):
        """
        Test that health check returns healthy status.
        """
        response = await client.get("/api/v1/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert data["database"] == "connected"
