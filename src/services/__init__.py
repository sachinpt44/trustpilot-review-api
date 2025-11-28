"""
Services Package
=================

This package contains the business logic layer of the application.
Services handle data retrieval, transformation, and any business rules.

Separating services from routes provides:
- Testability: Business logic can be unit tested without HTTP overhead
- Reusability: Same service methods can be used by different endpoints
- Clarity: Routes handle HTTP concerns, services handle data logic
"""

from src.services.review_service import ReviewService
from src.services.user_service import UserService

__all__ = ["ReviewService", "UserService"]
