# FastAPI + PostgreSQL + Redis Production Microservice Starter

A clean, production-ready asynchronous **FastAPI** microservice template demonstrating JWT authentication, Redis sliding-window rate limiting, cache-aside latency optimization, structured response-time telemetry, Docker Compose orchestration, and GitHub Actions CI.

Built by **[John Oluwadamilare Ajayi](https://www.linkedin.com/in/oluwadamilare-john)** ([Portfolio](https://v0-tosinjohn.vercel.app/)) — reflecting patterns used in production systems serving 10,000+ daily requests and cutting p95 API latency from 800ms to 180ms.

## Architecture

```mermaid
flowchart LR
    Client["Mobile / Web Client"] --> API["FastAPI Async API\n(JWT + Timing Middleware)"]
    API --> RL["Redis Sliding-Window\nRate Limiter"]
    API --> Cache["Redis Cache-Aside\n(Hot Read Paths)"]
    Cache -. Cache Miss .-> DB["PostgreSQL 16\n(Indexed Store)"]
```

## Key Features
- **Async FastAPI + Pydantic v2** with strict request/response schemas and `X-Response-Time-Ms` headers
- **JWT Bearer Authentication** (`POST /api/v1/auth/token`)
- **Sliding-Window Rate Limiting** backed by Redis (with graceful in-memory fallback for local tests)
- **Cache-Aside Read Acceleration** with automatic cache invalidation on writes
- **Containerized Stack** (`Dockerfile` + `docker-compose.yml` for FastAPI, PostgreSQL 16, and Redis 7)
- **Automated CI** (`.github/workflows/ci.yml` running `pytest`)

## Quick Start

### Local Development
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Docker Compose (API + PostgreSQL + Redis)
```bash
docker compose up --build
```

### Run Tests
```bash
pytest -v
```

## API Endpoints
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health & backend status |
| `POST` | `/api/v1/auth/token` | Issue signed JWT access token |
| `POST` | `/api/v1/transactions` | Create a transaction (invalidates cache) |
| `GET` | `/api/v1/transactions/{tx_id}` | Fetch transaction with Redis cache-aside + rate limiting |
