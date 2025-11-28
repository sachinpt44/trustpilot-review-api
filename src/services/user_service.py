"""
User Service Module
====================

This module handles all user-related data operations. Given that user
data contains PII (Personally Identifiable Information), this service
is a critical point for implementing data governance controls.

GDPR Relevance:
- This service would be called for Subject Access Requests (Art. 15)
- Contains the logic for user data retrieval
- In production, add audit logging for all PII access

Future Enhancements:
- Add methods for data pseudonymisation
- Implement Right to Erasure (Art. 17) logic
- Add consent checking before returning email
"""

import logging
from typing import Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import User, Review


logger = logging.getLogger(__name__)


class UserService:
    """
    Service class for user-related database operations.
    
    Important: All methods that access PII should be logged for audit
    purposes in a production environment.
    """
    
    @staticmethod
    async def get_user_by_id(
        db: AsyncSession,
        user_id: str
    ) -> Optional[User]:
        """
        Retrieve a user by their ID.
        
        This returns the full user record including PII (email).
        In production, consider:
        - Logging who accessed this data and when
        - Checking caller's authorisation level
        - Masking email for non-privileged callers
        
        Args:
            db: Async database session
            user_id: UUID of the user
            
        Returns:
            User object if found, None otherwise
        """
        # Log PII access for audit trail (in production, this would go to
        # a dedicated audit log system like CloudTrail or a SIEM)
        logger.info(f"PII ACCESS: Retrieving user data for user_id={user_id}")
        
        query = select(User).where(User.id == user_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_with_stats(
        db: AsyncSession,
        user_id: str
    ) -> Optional[Tuple[User, int, float]]:
        """
        Retrieve a user along with their review statistics.
        
        This provides the Legal team with context about the user's
        activity level without requiring a separate reviews query.
        
        The statistics returned are:
        - Total number of reviews submitted
        - Average rating given (helpful for identifying unusual patterns)
        
        Args:
            db: Async database session
            user_id: UUID of the user
            
        Returns:
            Tuple of (User, total_reviews, avg_rating) or None if not found
        """
        logger.info(f"PII ACCESS: Retrieving user with stats for user_id={user_id}")
        
        # First, get the user
        user = await UserService.get_user_by_id(db, user_id)
        if not user:
            return None
        
        # Then, calculate aggregated statistics
        # Using a separate query for clarity; could be combined for performance
        stats_query = (
            select(
                func.count(Review.id).label("total"),
                func.avg(Review.rating).label("avg_rating")
            )
            .where(Review.reviewer_id == user_id)
        )
        
        result = await db.execute(stats_query)
        stats = result.one()
        
        total_reviews = stats.total or 0
        avg_rating = round(float(stats.avg_rating or 0), 2)
        
        logger.info(
            f"User {user_id} stats: {total_reviews} reviews, "
            f"avg rating: {avg_rating}"
        )
        
        return (user, total_reviews, avg_rating)
    
    @staticmethod
    async def get_user_by_email(
        db: AsyncSession,
        email: str
    ) -> Optional[User]:
        """
        Retrieve a user by their email address.
        
        This is useful when the Legal team has an email but not a user ID.
        Email is indexed for efficient lookups.
        
        Args:
            db: Async database session
            email: Email address to search for
            
        Returns:
            User object if found, None otherwise
        """
        logger.info(f"PII ACCESS: Searching for user by email")  # Don't log email!
        
        query = select(User).where(User.email == email)
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def count_users(db: AsyncSession) -> int:
        """
        Get total count of users in the system.
        
        Useful for monitoring and capacity planning.
        
        Args:
            db: Async database session
            
        Returns:
            Total number of users
        """
        query = select(func.count(User.id))
        result = await db.execute(query)
        return result.scalar_one()
