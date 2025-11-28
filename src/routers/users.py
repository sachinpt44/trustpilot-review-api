"""
Users Router Module
====================

This module defines the API endpoints for user-related queries.
Returns user account information in CSV format.

IMPORTANT: This endpoint returns PII (Personally Identifiable Information).
In a production environment, access to these endpoints should be:
- Authenticated (verify caller identity)
- Authorised (check caller has permission to access PII)
- Audited (log all access for compliance)

GDPR Considerations:
- This endpoint serves Subject Access Requests (Art. 15)
- Access should be restricted to authorised personnel
- Consider implementing data minimisation (only return needed fields)
"""

import csv
import io
import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.services.user_service import UserService
from src.config import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(
    prefix="/users",
    tags=["Users"],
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
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction='ignore')
    
    writer.writeheader()
    writer.writerows(data)
    
    csv_content = output.getvalue()
    output.close()
    
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.get(
    "/{user_id}",
    summary="Get user account information",
    description="""
    Retrieve account information for a specific user, returned as a CSV file.
    
    This endpoint is designed for Legal team requests when they need
    account details for a particular user. It includes:
    - Basic account information (name, email, country)
    - Review activity statistics (total reviews, average rating)
    
    **PII Notice**: This endpoint returns email addresses which are 
    personally identifiable information. Access should be logged and
    restricted to authorised personnel only.
    
    **GDPR Context**: This endpoint can serve Subject Access Requests
    (Article 15) where a user requests all data held about them.
    """,
    response_class=Response,
)
async def get_user_info(
    user_id: str,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Endpoint to retrieve user account information.
    
    Args:
        user_id: UUID of the user
        db: Database session (injected)
        
    Returns:
        CSV file containing user account details and statistics
        
    Raises:
        HTTPException 404: If user is not found
    """
    # Log PII access for audit purposes
    # In production, include caller identity and purpose
    logger.info(
        f"API request: GET /users/{user_id} - "
        f"PII ACCESS LOGGED"
    )
    
    # Get user with aggregated stats
    result = await UserService.get_user_with_stats(db, user_id)
    
    if not result:
        logger.warning(f"User not found: {user_id}")
        raise HTTPException(
            status_code=404,
            detail=f"User with ID '{user_id}' not found"
        )
    
    user, total_reviews, avg_rating = result
    
    # Transform to list format for CSV
    # Even though it's a single row, we use the same CSV format for consistency
    data = [
        {
            "user_id": user.id,
            "name": user.name,
            "email": user.email,  # PII
            "country": user.country or "",
            "total_reviews": total_reviews,
            "avg_rating": avg_rating,
        }
    ]
    
    columns = ["user_id", "name", "email", "country", "total_reviews", "avg_rating"]
    
    # Generate filename - don't include PII in filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"user_info_{user_id[:8]}_{timestamp}.csv"
    
    logger.info(f"Returning user info for {user_id}")
    
    return generate_csv_response(data, columns, filename)


@router.get(
    "/search/email/{email}",
    summary="Find user by email",
    description="""
    Search for a user by their email address.
    
    This endpoint is useful when the Legal team knows the email but not
    the user ID. It returns the same information as the /users/{user_id}
    endpoint.
    
    **PII Notice**: Both the input (email) and output contain PII.
    
    Note: Email matching is exact (case-sensitive). Consider implementing
    case-insensitive matching for production.
    """,
    response_class=Response,
)
async def find_user_by_email(
    email: str,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Endpoint to find a user by email address.
    
    Args:
        email: Email address to search for
        db: Database session (injected)
        
    Returns:
        CSV file containing user account details
        
    Raises:
        HTTPException 404: If user is not found
    """
    # Don't log the actual email for privacy
    logger.info("API request: GET /users/search/email/* - PII ACCESS LOGGED")
    
    user = await UserService.get_user_by_email(db, email)
    
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User with specified email not found"
        )
    
    # Get full stats for this user
    result = await UserService.get_user_with_stats(db, user.id)
    user, total_reviews, avg_rating = result
    
    data = [
        {
            "user_id": user.id,
            "name": user.name,
            "email": user.email,
            "country": user.country or "",
            "total_reviews": total_reviews,
            "avg_rating": avg_rating,
        }
    ]
    
    columns = ["user_id", "name", "email", "country", "total_reviews", "avg_rating"]
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"user_info_{user.id[:8]}_{timestamp}.csv"
    
    return generate_csv_response(data, columns, filename)
