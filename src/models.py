"""
Database Models Module
=======================

This module defines the SQLAlchemy ORM models representing our data entities.
The data has been normalised from the flat file structure into three related
tables, following database normalisation best practices.

Data Governance Considerations:
- PII fields are clearly marked with comments
- Audit timestamps (created_at, updated_at) on all tables
- UUID primary keys for security (no sequential ID guessing)

In a production environment, I would enhance this with:
- Column-level encryption for PII fields using SQLAlchemy-Utils
- Row-level security policies in PostgreSQL
- Soft delete patterns (is_deleted flag) for compliance audits
"""

from datetime import datetime
from typing import List
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


class Business(Base):
    """
    Represents a business entity that can receive reviews.
    
    In Trustpilot's context, this would be a company profile that consumers
    can leave reviews for. Normalising this data allows us to:
    - Update business information in one place
    - Query all reviews for a business efficiently
    - Add business-specific metadata later (category, size, etc.)
    """
    __tablename__ = "businesses"
    
    # UUID as primary key - matches the source data format
    # Using String for SQLite compatibility; in PostgreSQL, use UUID type
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Audit timestamps - crucial for compliance and debugging
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    
    # Relationship to reviews - enables easy access via business.reviews
    reviews: Mapped[List["Review"]] = relationship(
        "Review", back_populates="business", lazy="selectin"
    )
    
    def __repr__(self) -> str:
        return f"<Business(id={self.id}, name={self.name})>"


class User(Base):
    """
    Represents a reviewer/user account.
    
    IMPORTANT: This table contains PII (Personally Identifiable Information).
    
    PII Fields:
    - email: Direct identifier, can be used to contact/identify the person
    - (IP addresses are stored in reviews table)
    
    GDPR Considerations:
    - Subject to Right to Access requests (Art. 15)
    - Subject to Right to Erasure requests (Art. 17)
    - May need to implement data retention policies
    
    For production, consider:
    - Encrypting email field at rest
    - Implementing pseudonymisation for analytics queries
    - Adding consent tracking columns
    """
    __tablename__ = "users"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    
    # PII FIELD - Contains personal email address
    # In production: Consider encryption or pseudonymisation
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    
    country: Mapped[str] = mapped_column(String(100), nullable=True)
    
    # Audit timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    
    # Relationship to reviews - enables easy access via user.reviews
    reviews: Mapped[List["Review"]] = relationship(
        "Review", back_populates="reviewer", lazy="selectin"
    )
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, name={self.name})>"


class Review(Base):
    """
    Represents a single review submitted by a user for a business.
    
    This is the core entity linking users to businesses through their feedback.
    Each review contains both structured data (rating) and unstructured data
    (title, content) which could be valuable for text analytics.
    
    PII Field:
    - ip_address: Can be used to geolocate users, considered indirect PII
    
    Performance Considerations:
    - Indexed on business_id for fast business lookups (most common query)
    - Indexed on reviewer_id for fast user lookups
    - review_date indexed for time-based queries
    
    The compound index on (business_id, review_date) optimises the common
    pattern of "recent reviews for business X".
    """
    __tablename__ = "reviews"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    
    # Foreign keys to related entities
    business_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("businesses.id"), nullable=False, index=True
    )
    reviewer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    
    # Review content
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=True)
    
    # PII FIELD - Can be used to locate/identify users
    # In production: Consider hashing or not storing at all
    ip_address: Mapped[str] = mapped_column(String(45), nullable=True)
    
    # When the review was originally submitted (from source data)
    review_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    
    # Audit timestamps for this record
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    
    # Relationships for easy navigation
    business: Mapped["Business"] = relationship("Business", back_populates="reviews")
    reviewer: Mapped["User"] = relationship("User", back_populates="reviews")
    
    # Compound index for common query pattern: recent reviews by business
    __table_args__ = (
        Index("ix_reviews_business_date", "business_id", "review_date"),
    )
    
    def __repr__(self) -> str:
        return f"<Review(id={self.id}, rating={self.rating}, business_id={self.business_id})>"
