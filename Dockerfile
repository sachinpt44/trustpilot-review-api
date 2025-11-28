# Trustpilot Review API - Dockerfile
# ==================================
# 
# This Dockerfile creates a production-ready container image for the API.
# Uses multi-stage build for smaller final image size.
#
# Build: docker build -t trustpilot-api .
# Run:   docker run -p 8000:8000 trustpilot-api

# Stage 1: Builder
# Install dependencies in a separate stage to leverage layer caching
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# Stage 2: Production
FROM python:3.11-slim

WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash appuser

# Copy application code
COPY --chown=appuser:appuser src/ src/
COPY --chown=appuser:appuser scripts/ scripts/

# Create data directory with proper permissions
RUN mkdir -p data && chown appuser:appuser data

# Switch to non-root user
USER appuser

# Expose the API port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')"

# Run the application
# Using uvicorn with multiple workers for production
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
