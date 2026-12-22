import asyncio
import httpx

from app.main import app


def _run(coro):
    return asyncio.run(coro)


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.request(method, path, **kwargs)


def test_health_endpoint() -> None:
    res = _run(_request("GET", "/health"))
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "X-Response-Time-Ms" in res.headers


def test_transaction_lifecycle_and_cache_hit() -> None:
    token_res = _run(_request("POST", "/api/v1/auth/token", json={"user_id": "john-ajayi"}))
    assert token_res.status_code == 200
    headers = {"Authorization": f"Bearer {token_res.json()['access_token']}"}

    create_res = _run(
        _request(
            "POST",
            "/api/v1/transactions",
            json={"amount": 250.0, "currency": "gbp", "reference": "PAY-001"},
            headers=headers,
        )
    )
    assert create_res.status_code == 201
    tx_id = create_res.json()["id"]

    first_get = _run(_request("GET", f"/api/v1/transactions/{tx_id}", headers=headers))
    assert first_get.status_code == 200
    assert first_get.headers["X-Cache"] == "MISS"

    second_get = _run(_request("GET", f"/api/v1/transactions/{tx_id}", headers=headers))
    assert second_get.status_code == 200
    assert second_get.headers["X-Cache"] == "HIT"
    assert second_get.json()["reference"] == "PAY-001"


def test_unauthorized_request_rejected() -> None:
    res = _run(_request("GET", "/api/v1/transactions/unknown-id"))
    assert res.status_code == 401
