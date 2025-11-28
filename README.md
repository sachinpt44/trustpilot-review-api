# Trustpilot Review API - Data Governance PoC

A proof-of-concept API service designed to handle ad-hoc data requests from the Legal team,
providing efficient access to review and user data in CSV format.

## Table of Contents

- [Overview](#overview)
- [Architecture Decisions](#architecture-decisions)
- [Data Model](#data-model)
- [API Endpoints](#api-endpoints)
- [Quick Start](#quick-start)
- [Running Tests](#running-tests)
- [Production Considerations](#production-considerations)
- [Cost Analysis](#cost-analysis)

---

## Overview

This solution addresses the Data Governance & Compliance team's need to efficiently handle
recurring ad-hoc data requests from the Legal team. Rather than manually querying databases
each time, this API provides standardised endpoints that return data in CSV format.

### Problem Statement

The Legal team frequently requests:
- Reviews for a specific business
- Reviews by a specific user
- User account information

### Solution

A RESTful API built with FastAPI that:
1. Ingests and normalises review data into a relational database
2. Provides type-safe, validated endpoints for common queries
3. Returns results in CSV format for easy consumption by non-technical stakeholders
4. Implements proper data governance patterns (audit logging, PII awareness)

---

## Architecture Decisions

### Why FastAPI?

I chose FastAPI over Flask or Django REST for several reasons:

| Aspect | FastAPI Advantage |
|--------|-------------------|
| **Performance** | Built on Starlette with async support - handles concurrent requests efficiently |
| **Type Safety** | Pydantic integration catches data issues at runtime, crucial for compliance |
| **Documentation** | Auto-generates OpenAPI/Swagger docs - helps Legal team understand available endpoints |
| **Modern Python** | Native async/await, type hints align with current Python best practices |

In a production AWS environment, FastAPI works excellently with API Gateway + Lambda or ECS.

### Why SQLite for the PoC?

For this proof-of-concept, SQLite provides:
- **Zero infrastructure**: No database server to configure
- **Portable**: Single file database, easy to share and test
- **SQL-compatible**: Same SQLAlchemy models work with PostgreSQL/MySQL in production

**Production Recommendation**: Migrate to Amazon RDS (PostgreSQL) or Aurora for:
- Concurrent write support
- Better scalability
- Point-in-time recovery
- Integration with AWS Lake Formation for governance

### Why Normalised Data Model?

The source data is denormalised (flat file). I've normalised it into three tables:

1. **Data Quality**: Eliminates redundancy (business names repeated per review)
2. **Query Performance**: Smaller tables = faster queries
3. **Compliance Ready**: User PII isolated in dedicated table for easier GDPR handling
4. **Flexibility**: Easy to extend (e.g., add business categories, user preferences)

---

## Data Model

```
┌─────────────────┐      ┌──────────────────────────────┐      ┌─────────────────┐
│    businesses   │      │           reviews            │      │      users      │
├─────────────────┤      ├──────────────────────────────┤      ├─────────────────┤
│ id (PK)         │◄────┐│ id (PK)                      │┌────►│ id (PK)         │
│ name            │     ││ business_id (FK)             ││     │ name            │
│ created_at      │     └┤ reviewer_id (FK)             ├┘     │ email (PII)     │
│ updated_at      │      │ title                        │      │ country         │
└─────────────────┘      │ rating                       │      │ created_at      │
                         │ content                      │      │ updated_at      │
                         │ ip_address (PII)             │      └─────────────────┘
                         │ review_date                  │
                         │ created_at                   │
                         │ updated_at                   │
                         └──────────────────────────────┘
```

### PII Handling Notes

Fields marked as **PII** (Personally Identifiable Information):
- `users.email` - Direct identifier
- `reviews.ip_address` - Indirect identifier (can locate users)

**Governance Recommendations for Production**:
1. Implement column-level encryption for PII fields
2. Add access logging to track who queries PII data
3. Consider pseudonymisation for analytics use cases
4. Set up data retention policies (auto-delete after X years)

---

## API Endpoints

### GET `/api/v1/reviews/business/{business_id}`

Returns all reviews for a specific business.

**Parameters:**
- `business_id` (path, required): UUID of the business

**Response:** CSV file with columns: review_id, title, rating, content, reviewer_name, review_date

**Example:**
```bash
curl -X GET "http://localhost:8000/api/v1/reviews/business/24a6a92a-f745-455f-b669-f2f02842039f" \
  -H "Accept: text/csv"
```

---

### GET `/api/v1/reviews/user/{user_id}`

Returns all reviews written by a specific user.

**Parameters:**
- `user_id` (path, required): UUID of the user

**Response:** CSV file with columns: review_id, business_name, title, rating, content, review_date

**Example:**
```bash
curl -X GET "http://localhost:8000/api/v1/reviews/user/9f51330e-f123-48b6-88fb-00020e824fc2" \
  -H "Accept: text/csv"
```

---

### GET `/api/v1/users/{user_id}`

Returns account information for a specific user.

**Parameters:**
- `user_id` (path, required): UUID of the user

**Response:** CSV file with columns: user_id, name, email, country, total_reviews, avg_rating

**Example:**
```bash
curl -X GET "http://localhost:8000/api/v1/users/9f51330e-f123-48b6-88fb-00020e824fc2" \
  -H "Accept: text/csv"
```

---

### GET `/api/v1/health`

Health check endpoint for monitoring.

---

## Quick Start

### Prerequisites

- Python 3.9+
- pip

### Option 1: Local Setup

```bash
# Clone the repository
git clone https://github.com/your-username/trustpilot-review-api.git
cd trustpilot-review-api

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Place the data file in the data directory
cp /path/to/tp_reviews.xlsx data/

# Run data ingestion
python scripts/ingest_data.py

# Start the API server
uvicorn src.main:app --reload

# API is now available at http://localhost:8000
# Swagger docs at http://localhost:8000/docs
```

### Option 2: Docker

```bash
# Build and run
docker-compose up --build

# API is now available at http://localhost:8000
```

---

## Running Tests

```bash
# Run all tests with coverage
pytest tests/ -v --cov=src --cov-report=term-missing

# Run specific test file
pytest tests/test_reviews.py -v

# Run with detailed output
pytest tests/ -v -s
```

---

## Production Considerations

### Scalability

| Current (PoC) | Production Recommendation |
|---------------|---------------------------|
| SQLite | PostgreSQL on RDS or Aurora Serverless |
| Single process | ECS Fargate with auto-scaling |
| Local file storage | S3 for data files |
| No caching | ElastiCache (Redis) for frequent queries |

### Security

For production deployment, implement:

1. **Authentication**: API Gateway with Cognito or API keys
2. **Authorisation**: Role-based access (Legal team vs. Engineering)
3. **Encryption**: TLS for transit, KMS for data at rest
4. **Audit Logging**: CloudWatch Logs with CloudTrail integration
5. **Rate Limiting**: API Gateway throttling

### Monitoring

Recommended setup:
- **Metrics**: CloudWatch custom metrics for request latency, error rates
- **Logging**: Structured JSON logs to CloudWatch Logs
- **Alerting**: SNS notifications for error thresholds
- **Tracing**: X-Ray for distributed tracing

### CI/CD Pipeline

```yaml
# Suggested GitLab CI stages
stages:
  - lint
  - test
  - build
  - deploy

# Include:
# - Black/Flake8 for code formatting
# - pytest with coverage threshold
# - Docker image build and push to ECR
# - Terraform apply for infrastructure
```

---

## Cost Analysis

### PoC (Current)

- **Infrastructure**: £0 (runs locally)
- **Development Time**: ~4-5 hours

### Production Estimate (AWS, UK Region)

| Component | Monthly Cost (USD) |
|-----------|-------------------|
| RDS PostgreSQL (db.t3.micro) | ~$15 |
| ECS Fargate (0.25 vCPU, 0.5GB) | ~$10 |
| API Gateway | ~$3.50 per million requests |
| CloudWatch | ~$5 |
| **Total (Low Traffic)** | **~$35/month** |

**Cost Optimisation Tips**:
1. Use Aurora Serverless for variable workloads
2. Implement caching to reduce database load
3. Use reserved capacity for predictable workloads

---

## Extending the Solution

### Adding New Query Types

The modular architecture makes it easy to add new endpoints:

1. Add a new method in `src/services/` for the business logic
2. Create a new route in `src/routers/`
3. Add corresponding tests
4. Document in this README

### Suggested Future Enhancements

1. **Batch Export**: Endpoint to export all data for a date range
2. **Search**: Full-text search across review content
3. **Aggregations**: Summary statistics endpoints
4. **Webhooks**: Notify systems when new reviews match criteria
5. **Data Masking**: Redact PII for non-privileged users

---

## Author

Sachin Thankachan  
Senior Data Engineer

---

## License

Internal use only - Trustpilot Assessment
