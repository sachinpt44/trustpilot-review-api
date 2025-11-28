"""
Routers Package
================

This package contains FastAPI router modules that define API endpoints.
Each router handles a specific resource type, keeping the code organised
and maintainable.

Router Responsibilities:
- Define HTTP endpoints (path, method, parameters)
- Validate request input using Pydantic schemas
- Call appropriate service methods
- Format and return responses
- Handle HTTP-specific errors (404, 400, etc.)
"""

from src.routers.reviews import router as reviews_router
from src.routers.users import router as users_router

__all__ = ["reviews_router", "users_router"]
