"""
Data Ingestion Script
======================

This script handles the ETL (Extract, Transform, Load) process for the
Trustpilot review data. It reads the source Excel file, cleans and
transforms the data, then loads it into the SQLite database.

Data Quality Checks Performed:
1. Duplicate removal (based on Review ID)
2. Date parsing and normalisation
3. Data type validation
4. Foreign key integrity (via table creation order)

Usage:
    python scripts/ingest_data.py
    
    Or with custom file path:
    python scripts/ingest_data.py --file /path/to/data.xlsx

For production environments, consider:
- Using Airflow/Dagster for orchestration
- Implementing incremental loading
- Adding data validation with Great Expectations
- Storing raw data in S3 before processing
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models import Base, Business, User, Review
from src.config import get_settings


# Configure logging for the script
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def parse_datetime(date_string: str) -> datetime:
    """
    Parse datetime string with timezone information.
    
    The source data contains timezone-aware datetime strings like:
    '2024-10-17 10:43:39+0200'
    
    We parse these and convert to UTC for consistent storage.
    
    Args:
        date_string: Datetime string from source data
        
    Returns:
        Python datetime object (timezone-naive, representing UTC)
    """
    try:
        # Parse the datetime with timezone
        dt = pd.to_datetime(date_string, utc=True)
        # Return as naive datetime (SQLite doesn't support timezone)
        return dt.replace(tzinfo=None)
    except Exception as e:
        logger.warning(f"Failed to parse date '{date_string}': {e}")
        return datetime.utcnow()


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean and validate the source DataFrame.
    
    This function performs several data quality operations:
    1. Remove duplicate reviews (keep first occurrence)
    2. Standardise column names
    3. Handle missing values
    4. Validate data types
    
    Args:
        df: Raw DataFrame from Excel file
        
    Returns:
        Cleaned DataFrame ready for loading
    """
    logger.info(f"Starting data cleaning. Initial rows: {len(df)}")
    
    # Step 1: Remove duplicates based on Review Id
    initial_count = len(df)
    df = df.drop_duplicates(subset=['Review Id'], keep='first')
    duplicates_removed = initial_count - len(df)
    if duplicates_removed > 0:
        logger.info(f"Removed {duplicates_removed} duplicate reviews")
    
    # Step 2: Handle missing values
    # For critical fields, we could raise errors; for optional ones, fill defaults
    df['Review Content'] = df['Review Content'].fillna('')
    df['Reviewer Country'] = df['Reviewer Country'].fillna('Unknown')
    
    # Step 3: Validate rating range
    invalid_ratings = df[(df['Review Rating'] < 1) | (df['Review Rating'] > 5)]
    if len(invalid_ratings) > 0:
        logger.warning(f"Found {len(invalid_ratings)} reviews with invalid ratings")
        # Clip ratings to valid range
        df['Review Rating'] = df['Review Rating'].clip(1, 5)
    
    # Step 4: Validate email format (basic check)
    invalid_emails = df[~df['Email Address'].str.contains('@', na=False)]
    if len(invalid_emails) > 0:
        logger.warning(f"Found {len(invalid_emails)} potentially invalid emails")
    
    logger.info(f"Data cleaning complete. Final rows: {len(df)}")
    
    return df


def extract_entities(df: pd.DataFrame) -> tuple:
    """
    Extract normalised entities from the flat DataFrame.
    
    The source data is denormalised - business and user information is
    repeated for each review. We extract unique entities to populate
    our normalised tables.
    
    Args:
        df: Cleaned DataFrame
        
    Returns:
        Tuple of (businesses_df, users_df, reviews_df)
    """
    logger.info("Extracting normalised entities...")
    
    # Extract unique businesses
    businesses = df[['Business Id', 'Business Name']].drop_duplicates()
    businesses.columns = ['id', 'name']
    logger.info(f"Found {len(businesses)} unique businesses")
    
    # Extract unique users
    users = df[['Reviewer Id', 'Reviewer Name', 'Email Address', 'Reviewer Country']].drop_duplicates()
    users.columns = ['id', 'name', 'email', 'country']
    logger.info(f"Found {len(users)} unique users")
    
    # Prepare reviews (linking to business and user by ID)
    reviews = df[[
        'Review Id', 'Business Id', 'Reviewer Id', 'Review Title',
        'Review Rating', 'Review Content', 'Review IP Address', 'Review Date'
    ]].copy()
    reviews.columns = [
        'id', 'business_id', 'reviewer_id', 'title',
        'rating', 'content', 'ip_address', 'review_date'
    ]
    
    # Parse dates
    reviews['review_date'] = reviews['review_date'].apply(parse_datetime)
    
    logger.info(f"Prepared {len(reviews)} reviews for loading")
    
    return businesses, users, reviews


def load_to_database(businesses_df: pd.DataFrame, users_df: pd.DataFrame, 
                     reviews_df: pd.DataFrame, db_url: str):
    """
    Load the normalised data into the database.
    
    This function:
    1. Creates tables if they don't exist
    2. Clears existing data (full refresh strategy)
    3. Loads data in correct order (businesses, users, then reviews)
    
    Args:
        businesses_df: DataFrame of unique businesses
        users_df: DataFrame of unique users
        reviews_df: DataFrame of reviews
        db_url: Database connection URL
    """
    logger.info(f"Connecting to database: {db_url}")
    
    # Create sync engine for pandas to_sql
    # Remove async prefix if present
    sync_url = db_url.replace("+aiosqlite", "")
    engine = create_engine(sync_url, echo=False)
    
    # Create tables
    Base.metadata.create_all(engine)
    logger.info("Database tables created/verified")
    
    # Create session for operations
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Clear existing data (in reverse order due to foreign keys)
        logger.info("Clearing existing data...")
        session.execute(text("DELETE FROM reviews"))
        session.execute(text("DELETE FROM users"))
        session.execute(text("DELETE FROM businesses"))
        session.commit()
        
        # Add timestamps to DataFrames
        now = datetime.utcnow()
        
        # Load businesses
        logger.info("Loading businesses...")
        businesses_df['created_at'] = now
        businesses_df['updated_at'] = now
        businesses_df.to_sql('businesses', engine, if_exists='append', index=False)
        
        # Load users
        logger.info("Loading users...")
        users_df['created_at'] = now
        users_df['updated_at'] = now
        users_df.to_sql('users', engine, if_exists='append', index=False)
        
        # Load reviews
        logger.info("Loading reviews...")
        reviews_df['created_at'] = now
        reviews_df['updated_at'] = now
        reviews_df.to_sql('reviews', engine, if_exists='append', index=False)
        
        session.commit()
        logger.info("Data load complete!")
        
        # Print summary statistics
        logger.info("=" * 50)
        logger.info("LOAD SUMMARY")
        logger.info("=" * 50)
        logger.info(f"Businesses loaded: {len(businesses_df)}")
        logger.info(f"Users loaded: {len(users_df)}")
        logger.info(f"Reviews loaded: {len(reviews_df)}")
        logger.info("=" * 50)
        
    except Exception as e:
        session.rollback()
        logger.error(f"Error loading data: {e}")
        raise
    finally:
        session.close()
        engine.dispose()


def main():
    """
    Main entry point for the ingestion script.
    """
    parser = argparse.ArgumentParser(
        description="Ingest Trustpilot review data into the database"
    )
    parser.add_argument(
        "--file",
        type=str,
        default="data/tp_reviews.xlsx",
        help="Path to the Excel file to ingest"
    )
    parser.add_argument(
        "--database",
        type=str,
        default=None,
        help="Database URL (defaults to config setting)"
    )
    
    args = parser.parse_args()
    
    # Get settings
    settings = get_settings()
    db_url = args.database or settings.database_url
    
    # Check if file exists
    file_path = Path(args.file)
    if not file_path.exists():
        logger.error(f"File not found: {file_path}")
        sys.exit(1)
    
    logger.info(f"Starting ingestion from: {file_path}")
    
    # Step 1: Extract - Read the Excel file
    logger.info("Reading Excel file...")
    df = pd.read_excel(file_path)
    logger.info(f"Read {len(df)} rows from source file")
    
    # Step 2: Transform - Clean and normalise
    df = clean_dataframe(df)
    businesses, users, reviews = extract_entities(df)
    
    # Step 3: Load - Insert into database
    load_to_database(businesses, users, reviews, db_url)
    
    logger.info("Ingestion completed successfully!")


if __name__ == "__main__":
    main()
