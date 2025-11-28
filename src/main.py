"""
Trustpilot Review API - Main Application
=========================================

This is the entry point for the FastAPI application. It configures:
- Application metadata (title, version, description)
- Middleware (CORS, logging, etc.)
- Route registration
- Startup/shutdown event handlers

Running the Application:
    Development: uvicorn src.main:app --reload
    Production:  uvicorn src.main:app --host 0.0.0.0 --port 8000 --workers 4

API Documentation:
    Once running, visit:
    - Swagger UI: http://localhost:8000/docs
    - ReDoc: http://localhost:8000/redoc
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import get_settings
from src.database import create_tables, engine
from src.routers import reviews_router, users_router
from src.schemas import HealthCheckResponse


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application startup and shutdown events.
    
    Startup:
    - Create database tables if they don't exist
    - Log application start
    
    Shutdown:
    - Clean up database connections
    - Log application stop
    """
    # Startup
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    await create_tables()
    logger.info("Database tables created/verified")
    
    yield  # Application runs here
    
    # Shutdown
    logger.info("Shutting down application")
    await engine.dispose()
    logger.info("Database connections closed")


# Create FastAPI application with comprehensive metadata
# This metadata appears in the auto-generated Swagger/OpenAPI docs
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="""
## Trustpilot Review API

A proof-of-concept API for handling ad-hoc data requests from the Legal team.

### Features

* **Review Queries**: Retrieve reviews by business or by user
* **User Information**: Access user account details and review statistics
* **CSV Export**: All endpoints return data in CSV format for easy consumption

### Use Cases

* Provide reviews for business X
* Provide reviews by user Y
* Provide user account information for user Z

### Authentication

This PoC does not implement authentication. In production, all endpoints
would require proper authentication and authorisation.

### Data Governance Notes

* PII fields (email, IP address) are clearly marked in the data model
* All PII access is logged for audit purposes
* Consider implementing column-level encryption for sensitive data
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS middleware
# In production, restrict origins to known clients only
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production!
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Middleware to log all incoming requests.
    
    This provides basic request logging for debugging and monitoring.
    In production, you'd want more sophisticated logging with:
    - Request ID for tracing
    - Response time metrics
    - Integration with CloudWatch or similar
    """
    start_time = datetime.utcnow()
    
    # Log request
    logger.info(f"Request: {request.method} {request.url.path}")
    
    # Process request
    response = await call_next(request)
    
    # Calculate duration
    duration = (datetime.utcnow() - start_time).total_seconds()
    
    # Log response
    logger.info(
        f"Response: {request.method} {request.url.path} - "
        f"Status: {response.status_code} - Duration: {duration:.3f}s"
    )
    
    return response


# Register routers with API prefix
app.include_router(reviews_router, prefix=settings.api_prefix)
app.include_router(users_router, prefix=settings.api_prefix)


@app.get("/", include_in_schema=False)
async def root():
    """
    Root endpoint - redirects to API documentation.
    """
    return {
        "message": f"Welcome to {settings.app_name}",
        "docs": "/docs",
        "version": settings.app_version
    }


@app.get(
    f"{settings.api_prefix}/health",
    response_model=HealthCheckResponse,
    tags=["Health"],
    summary="Health check endpoint",
    description="Returns the health status of the API and its dependencies."
)
async def health_check():
    """
    Health check endpoint for monitoring and load balancer configuration.
    
    Returns:
        - Service status
        - API version
        - Database connectivity status
    
    This endpoint is used by:
    - Load balancers to determine if the instance is healthy
    - Monitoring systems for uptime tracking
    - Operations team for quick status checks
    """
    # In production, actually test database connectivity
    db_status = "connected"
    
    return HealthCheckResponse(
        status="healthy",
        version=settings.app_version,
        database=db_status
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global exception handler for unexpected errors.
    
    Logs the full error for debugging while returning a safe message
    to the client (avoiding information leakage about internal errors).
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal error occurred. Please try again later.",
            "error_code": "INTERNAL_ERROR"
        }
    )


# Entry point for running directly with Python
if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )
