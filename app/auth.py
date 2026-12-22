import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any


JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-in-production")
JWT_TTL_SECONDS = int(os.getenv("JWT_TTL_SECONDS", "3600"))


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(subject: str, ttl_seconds: int = JWT_TTL_SECONDS) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload_dict = {
        "sub": subject,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl_seconds,
    }
    payload = _b64url_encode(json.dumps(payload_dict).encode())
    signing_input = f"{header}.{payload}".encode()
    signature = hmac.new(JWT_SECRET.encode(), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(signature)}"


def verify_access_token(token: str) -> dict[str, Any]:
    try:
        header, payload, sig = token.split(".")
    except ValueError as exc:
        raise ValueError("Malformed JWT") from exc

    signing_input = f"{header}.{payload}".encode()
    expected = hmac.new(JWT_SECRET.encode(), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, _b64url_decode(sig)):
        raise ValueError("Invalid token signature")

    claims = json.loads(_b64url_decode(payload).decode())
    if claims.get("exp", 0) < int(time.time()):
        raise ValueError("Token expired")
    return claims
