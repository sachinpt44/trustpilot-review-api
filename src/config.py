"""
Configuration Management Module
================================

This module centralises all application configuration using Pydantic's settings
management. It supports loading from environment variables and .env files,
making it easy to configure different environments (dev, staging, prod).

Why Pydantic Settings?
- Type validation at startup (fail fast if misconfigured)
- Environment variable support out of the box
- Documentation through type hints
- Works seamlessly with FastAPI's dependency injection
"""

from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    All settings have sensible defaults for local development,
    but should be overridden in production via environment variables.
    """
    
    # Application metadata - useful for API documentation and logging
    app_name: str = "Trustpilot Review API"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Database configuration
    # For production, this would be a PostgreSQL connection string like:
    # postgresql://user:pass@rds-instance.region.rds.amazonaws.com/dbname
    database_url: str = "sqlite:///./data/reviews.db"
    
    # API configuration
    api_prefix: str = "/api/v1"
    
    # CSV export settings
    csv_date_format: str = "%Y-%m-%d %H:%M:%S"
    
    # Logging level - set to DEBUG for development, INFO/WARNING for production
    log_level: str = "INFO"
    
    class Config:
        """
        Pydantic configuration for settings loading.
        
        The env_file setting allows local development to use a .env file,
        while production deployments use actual environment variables.
        """
        env_file = ".env"
        env_file_encoding = "utf-8"
        # Prefix for environment variables (e.g., TP_DATABASE_URL)
        # Uncomment for production to avoid conflicts with other apps
        # env_prefix = "TP_"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached application settings.
    
    Using lru_cache ensures we only load settings once per application
    lifetime, avoiding repeated file I/O and environment variable lookups.
    
    Returns:
        Settings: The application configuration object
    """
    return Settings()
