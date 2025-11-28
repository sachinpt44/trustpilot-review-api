"""
Pydantic Schemas Module
========================

This module defines Pydantic models for API request/response validation.
These schemas provide:

1. Input Validation: Ensures incoming data meets our requirements
2. Serialisation: Controls how data is formatted in responses
3. Documentation: Powers the auto-generated OpenAPI/Swagger docs

Why Pydantic for a Data Governance API?
- Type safety catches data issues before they reach the database
- Clear contracts between API consumers and our service
- Automatic validation error messages help debug integration issues
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class BusinessSchema(BaseModel):
    """
    Schema for business entity representation.
    
    Used in API responses when business information is included.
    """
    id: str = Field(..., description="Unique identifier for the business (UUID)")
    name: str = Field(..., description="Business display name")
    
    model_config = ConfigDict(from_attributes=True)


class UserSchema(BaseModel):
    """
    Schema for user account information.
    
    Note: This contains PII. In production, you might want to create
    separate schemas for different access levels:
    - UserPublicSchema: name, country only
    - UserFullSchema: includes email (for authorised personnel only)
    """
    id: str = Field(..., description="Unique identifier for the user (UUID)")
    name: str = Field(..., description="User's display name")
    email: EmailStr = Field(..., description="User's email address (PII)")
    country: Optional[str] = Field(None, description="User's country")
    
    model_config = ConfigDict(from_attributes=True)


class UserWithStatsSchema(UserSchema):
    """
    Extended user schema that includes aggregated review statistics.
    
    This provides the Legal team with a quick overview of user activity
    without needing to query reviews separately.
    """
    total_reviews: int = Field(..., description="Total number of reviews by this user")
    avg_rating: float = Field(..., description="Average rating given by this user")


class ReviewSchema(BaseModel):
    """
    Schema for individual review data.
    
    Contains the core review information. The reviewer and business
    relationships are represented as nested objects when needed.
    """
    id: str = Field(..., description="Unique identifier for the review (UUID)")
    title: str = Field(..., description="Review headline/title")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1-5 stars")
    content: Optional[str] = Field(None, description="Full review text")
    ip_address: Optional[str] = Field(None, description="Reviewer's IP address (PII)")
    review_date: datetime = Field(..., description="When the review was submitted")
    
    model_config = ConfigDict(from_attributes=True)


class ReviewWithBusinessSchema(ReviewSchema):
    """
    Review schema that includes the associated business information.
    
    Used when returning reviews by user (need to know which business
    each review is for).
    """
    business_name: str = Field(..., description="Name of the reviewed business")


class ReviewWithReviewerSchema(ReviewSchema):
    """
    Review schema that includes the reviewer information.
    
    Used when returning reviews for a business (need to know who
    wrote each review).
    """
    reviewer_name: str = Field(..., description="Name of the reviewer")


class HealthCheckResponse(BaseModel):
    """
    Schema for the health check endpoint response.
    
    Simple status check used by load balancers and monitoring systems
    to verify the service is running and can connect to its dependencies.
    """
    status: str = Field(..., description="Service status ('healthy' or 'unhealthy')")
    version: str = Field(..., description="API version")
    database: str = Field(..., description="Database connection status")


class ErrorResponse(BaseModel):
    """
    Schema for error responses.
    
    Provides consistent error formatting across all endpoints.
    """
    detail: str = Field(..., description="Human-readable error message")
    error_code: Optional[str] = Field(None, description="Machine-readable error code")
