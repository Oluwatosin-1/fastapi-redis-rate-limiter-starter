import os
import time
import uuid
from typing import Dict

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app.auth import create_access_token, verify_access_token
from app.cache import CacheAndRateLimiter


RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "60"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

app = FastAPI(
    title="FastAPI + Redis Microservice Starter",
    version="1.0.0",
    description="Async FastAPI service with JWT auth, sliding-window rate limiting, and cache-aside latency optimization.",
)

cache = CacheAndRateLimiter()
_transactions_store: Dict[str, dict] = {}


class TokenRequest(BaseModel):
    user_id: str = Field(..., min_length=2, max_length=64)


class TransactionCreate(BaseModel):
    amount: float = Field(..., gt=0)
    currency: str = Field(default="GBP", min_length=3, max_length=3)
    reference: str = Field(..., min_length=2, max_length=120)


@app.middleware("http")
async def add_response_timing(request: Request, call_next) -> Response:
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


def require_user(authorization: str = Header(default="")) -> str:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        claims = verify_access_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    return str(claims["sub"])


def enforce_rate_limit(user_id: str = Depends(require_user)) -> str:
    allowed, _ = cache.allow_request(
        key=f"rl:{user_id}",
        max_requests=RATE_LIMIT_MAX_REQUESTS,
        window_seconds=RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please retry later.",
        )
    return user_id


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "cache_backend": cache.backend}


@app.post("/api/v1/auth/token")
async def issue_token(body: TokenRequest) -> dict:
    return {"access_token": create_access_token(body.user_id), "token_type": "bearer"}


@app.post("/api/v1/transactions", status_code=status.HTTP_201_CREATED)
async def create_transaction(
    payload: TransactionCreate,
    user_id: str = Depends(enforce_rate_limit),
) -> dict:
    tx_id = str(uuid.uuid4())
    record = {
        "id": tx_id,
        "owner": user_id,
        "amount": payload.amount,
        "currency": payload.currency.upper(),
        "reference": payload.reference,
        "status": "completed",
    }
    _transactions_store[tx_id] = record
    cache.delete(f"tx:{tx_id}")
    return record


@app.get("/api/v1/transactions/{tx_id}")
async def get_transaction(
    tx_id: str,
    response: Response,
    user_id: str = Depends(enforce_rate_limit),
) -> dict:
    cache_key = f"tx:{tx_id}"
    cached = cache.get_json(cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    record = _transactions_store.get(tx_id)
    if record is None or record["owner"] != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    cache.set_json(cache_key, record, ttl_seconds=120)
    response.headers["X-Cache"] = "MISS"
    return record
