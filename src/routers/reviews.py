"""
Reviews Router Module
======================

This module defines the API endpoints for review-related queries.
All endpoints return data in CSV format as requested by the Legal team.

Why CSV?
- Easy to open in Excel (Legal team's preferred tool)
- Simple format that's human-readable
- Can be imported into other systems easily
- No additional software required to view

Response Headers:
- Content-Type: text/csv
- Content-Disposition: attachment; filename="..." (triggers download)
"""

import csv
import io
import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.services.review_service import ReviewService
from src.config import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()

# Create router with prefix and tags for OpenAPI documentation
router = APIRouter(
    prefix="/reviews",
    tags=["Reviews"],
    responses={404: {"description": "Not found"}},
)


def generate_csv_response(
    data: list,
    columns: list,
    filename: str
) -> Response:
    """
    Helper function to generate a CSV response from data.
    
    Args:
        data: List of dictionaries containing the data
        columns: List of column headers
        filename: Suggested filename for the download
        
    Returns:
        FastAPI Response with CSV content
    """
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction='ignore')
    
    writer.writeheader()
    writer.writerows(data)
    
    csv_content = output.getvalue()
    output.close()
    
    # Return as downloadable CSV file
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.get(
    "/business/{business_id}",
    summary="Get reviews for a business",
    description="""
    Retrieve all reviews for a specific business, returned as a CSV file.
    
    This endpoint is designed for Legal team data requests when they need
    all reviews associated with a particular company.
    
    The CSV includes: review_id, title, rating, content, reviewer_name, review_date
    """,
    response_class=Response,
)
async def get_reviews_by_business(
    business_id: str,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Endpoint to retrieve all reviews for a given business ID.
    
    Args:
        business_id: UUID of the business
        db: Database session (injected)
        
    Returns:
        CSV file containing all reviews for the business
        
    Raises:
        HTTPException 404: If business is not found
    """
    logger.info(f"API request: GET /reviews/business/{business_id}")
    
    # First, verify the business exists
    business = await ReviewService.get_business_by_id(db, business_id)
    if not business:
        logger.warning(f"Business not found: {business_id}")
        raise HTTPException(
            status_code=404,
            detail=f"Business with ID '{business_id}' not found"
        )
    
    # Get all reviews for this business
    reviews = await ReviewService.get_reviews_by_business(db, business_id)
    
    # Transform to list of dicts for CSV generation
    # Note: We format dates for human readability in CSV
    data = [
        {
            "review_id": review.id,
            "title": review.title,
            "rating": review.rating,
            "content": review.content or "",
            "reviewer_name": review.reviewer.name if review.reviewer else "Unknown",
            "review_date": review.review_date.strftime(settings.csv_date_format),
        }
        for review in reviews
    ]
    
    columns = ["review_id", "title", "rating", "content", "reviewer_name", "review_date"]
    
    # Generate filename with business name and timestamp
    safe_name = "".join(c if c.isalnum() else "_" for c in business.name)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"reviews_{safe_name}_{timestamp}.csv"
    
    logger.info(f"Returning {len(data)} reviews for business {business_id}")
    
    return generate_csv_response(data, columns, filename)


@router.get(
    "/user/{user_id}",
    summary="Get reviews by a user",
    description="""
    Retrieve all reviews written by a specific user, returned as a CSV file.
    
    This endpoint is useful for:
    - Investigating user review patterns
    - Responding to Subject Access Requests (GDPR Art. 15)
    - Compiling evidence for dispute resolution
    
    The CSV includes: review_id, business_name, title, rating, content, review_date
    """,
    response_class=Response,
)
async def get_reviews_by_user(
    user_id: str,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Endpoint to retrieve all reviews written by a given user.
    
    Args:
        user_id: UUID of the user/reviewer
        db: Database session (injected)
        
    Returns:
        CSV file containing all reviews by the user
        
    Raises:
        HTTPException 404: If no reviews found for user
    """
    logger.info(f"API request: GET /reviews/user/{user_id}")
    
    # Get all reviews by this user
    reviews = await ReviewService.get_reviews_by_user(db, user_id)
    
    if not reviews:
        # Check if user exists but has no reviews vs. user doesn't exist
        # For simplicity, we return 404 either way in this PoC
        logger.warning(f"No reviews found for user: {user_id}")
        raise HTTPException(
            status_code=404,
            detail=f"No reviews found for user ID '{user_id}'"
        )
    
    # Transform to list of dicts for CSV generation
    data = [
        {
            "review_id": review.id,
            "business_name": review.business.name if review.business else "Unknown",
            "title": review.title,
            "rating": review.rating,
            "content": review.content or "",
            "review_date": review.review_date.strftime(settings.csv_date_format),
        }
        for review in reviews
    ]
    
    columns = ["review_id", "business_name", "title", "rating", "content", "review_date"]
    
    # Generate filename with timestamp
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"reviews_user_{user_id[:8]}_{timestamp}.csv"
    
    logger.info(f"Returning {len(data)} reviews for user {user_id}")
    
    return generate_csv_response(data, columns, filename)


@router.get(
    "/businesses",
    summary="List all businesses",
    description="""
    Get a list of all businesses in the system.
    
    This helper endpoint allows users to discover available business IDs
    for querying. Useful for building integrations or UIs.
    """,
    response_class=Response,
)
async def list_businesses(
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Endpoint to list all businesses.
    
    Returns a CSV with business IDs and names for reference.
    """
    logger.info("API request: GET /reviews/businesses")
    
    businesses = await ReviewService.get_all_businesses(db)
    
    data = [
        {
            "business_id": business.id,
            "business_name": business.name,
        }
        for business in businesses
    ]
    
    columns = ["business_id", "business_name"]
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"businesses_list_{timestamp}.csv"
    
    return generate_csv_response(data, columns, filename)
