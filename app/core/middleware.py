from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class SecurityAndRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, default_limit: int, auth_limit: int) -> None:
        super().__init__(app)
        self.default_limit = default_limit
        self.auth_limit = auth_limit
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.trace_id = trace_id
        started = time.perf_counter()

        if request.url.path.startswith("/api") and request.method != "OPTIONS":
            client_ip = request.client.host if request.client else "unknown"
            is_auth = request.url.path.startswith("/api/auth")
            limit = self.auth_limit if is_auth else self.default_limit
            key = f"{client_ip}:{'auth' if is_auth else 'api'}"
            now = time.monotonic()
            with self._lock:
                bucket = self._requests[key]
                cutoff = now - 60
                while bucket and bucket[0] < cutoff:
                    bucket.popleft()
                if len(bucket) >= limit:
                    return JSONResponse(
                        status_code=429,
                        content={
                            "type": "https://agendahub.local/errors/rate-limit",
                            "title": "Too many requests",
                            "status": 429,
                            "detail": "Request limit exceeded. Try again shortly.",
                            "code": "rate_limit_exceeded",
                            "traceId": trace_id,
                        },
                        headers={"Retry-After": "60", "X-Request-Id": trace_id},
                    )
                bucket.append(now)

        response = await call_next(request)
        duration = time.perf_counter() - started
        metrics = request.app.state.metrics
        metrics["requests_total"] += 1
        metrics["request_duration_seconds_total"] += duration
        if response.status_code >= 400:
            metrics["errors_total"] += 1

        response.headers["X-Request-Id"] = trace_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        return response
