"""
Review Service Module
======================

This module encapsulates all business logic related to review data retrieval.
It acts as an intermediary between the API routes and the database, providing
a clean interface for querying review data.

Design Principles:
- Single Responsibility: Only handles review-related operations
- Database Abstraction: Routes don't need to know SQL details
- Testable: Can be tested with mock database sessions
"""

import logging
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import Review, Business, User


# Configure module-level logger for debugging and monitoring
logger = logging.getLogger(__name__)


class ReviewService:
    """
    Service class for review-related database operations.
    
    All methods are static and take a database session as parameter,
    making them easy to use with FastAPI's dependency injection.
    
    Performance Considerations:
    - Uses selectinload for eager loading related entities
    - Queries use indexed columns for efficient lookups
    - Results are not paginated (acceptable for PoC, add for production)
    """
    
    @staticmethod
    async def get_reviews_by_business(
        db: AsyncSession,
        business_id: str
    ) -> List[Review]:
        """
        Retrieve all reviews for a specific business.
        
        This is the most common query pattern from the Legal team -
        "Give me all reviews for company X".
        
        Args:
            db: Async database session
            business_id: UUID of the business to query
            
        Returns:
            List of Review objects with reviewer relationship loaded
            
        Performance Note:
            The business_id column is indexed, so this query is efficient
            even with millions of reviews. For very large result sets,
            consider adding pagination.
        """
        logger.info(f"Fetching reviews for business: {business_id}")
        
        query = (
            select(Review)
            .where(Review.business_id == business_id)
            .options(selectinload(Review.reviewer))  # Eager load reviewer
            .order_by(Review.review_date.desc())  # Most recent first
        )
        
        result = await db.execute(query)
        reviews = result.scalars().all()
        
        logger.info(f"Found {len(reviews)} reviews for business {business_id}")
        return list(reviews)
    
    @staticmethod
    async def get_reviews_by_user(
        db: AsyncSession,
        user_id: str
    ) -> List[Review]:
        """
        Retrieve all reviews written by a specific user.
        
        This query supports Legal requests like "Show me all reviews
        submitted by user Y" - useful for investigating user behaviour
        or responding to data subject access requests (GDPR Art. 15).
        
        Args:
            db: Async database session
            user_id: UUID of the user/reviewer
            
        Returns:
            List of Review objects with business relationship loaded
        """
        logger.info(f"Fetching reviews by user: {user_id}")
        
        query = (
            select(Review)
            .where(Review.reviewer_id == user_id)
            .options(selectinload(Review.business))  # Eager load business
            .order_by(Review.review_date.desc())
        )
        
        result = await db.execute(query)
        reviews = result.scalars().all()
        
        logger.info(f"Found {len(reviews)} reviews by user {user_id}")
        return list(reviews)
    
    @staticmethod
    async def get_business_by_id(
        db: AsyncSession,
        business_id: str
    ) -> Optional[Business]:
        """
        Retrieve a business by its ID.
        
        Used to validate that a business exists before querying reviews.
        
        Args:
            db: Async database session
            business_id: UUID of the business
            
        Returns:
            Business object if found, None otherwise
        """
        query = select(Business).where(Business.id == business_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_all_businesses(db: AsyncSession) -> List[Business]:
        """
        Retrieve all businesses in the system.
        
        Useful for providing a lookup/autocomplete feature or for
        the Legal team to see what businesses are available to query.
        
        Args:
            db: Async database session
            
        Returns:
            List of all Business objects
        """
        query = select(Business).order_by(Business.name)
        result = await db.execute(query)
        return list(result.scalars().all())
