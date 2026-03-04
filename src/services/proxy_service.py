import httpx
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from src.config.settings import settings
from src.services.rate_limiter import rate_limiter, RateLimitExceeded
from src.services.circuit_breaker import circuit_breaker
import logging

logger = logging.getLogger(__name__)

# Using a global client for connection pooling
http_client = httpx.AsyncClient(timeout=httpx.Timeout(10.0))

async def forward_request(request: Request, path: str):
    # 1. Rate Limiting
    client_ip = request.headers.get("X-Forwarded-For", request.client.host).split(",")[0].strip()
    logger.info(f"Incoming request: method={request.method} path={path} remote_ip={client_ip}")
    
    try:
        await rate_limiter.check_rate_limit(client_ip)
    except RateLimitExceeded as e:
        logger.warning(f"Rate limit event: status=REJECTED ip={client_ip} retry_after={e.retry_after}")
        return JSONResponse(
            status_code=429,
            content={"error": "Too many requests, please try again later."},
            headers={"Retry-After": str(e.retry_after)}
        )

    # 2. Circuit Breaker
    if not await circuit_breaker.check_request_allowed():
        return JSONResponse(
            status_code=503,
            content={"error": "Service temporarily unavailable due to circuit open."}
        )

    # 3. Proxy Request
    upstream_url = f"{settings.UPSTREAM_URL}/{path}"
    
    # Prepare headers, forwarding them. We remove host to let httpx handle it
    headers = dict(request.headers)
    headers.pop("host", None)
    
    body = await request.body()
    method = request.method
    params = dict(request.query_params)

    try:
        # Send request to upstream
        upstream_response = await http_client.request(
            method=method,
            url=upstream_url,
            headers=headers,
            params=params,
            content=body
        )
        
        logger.info(f"Upstream response: status={upstream_response.status_code} path={path}")

        # Determine success/failure for circuit breaker
        if 500 <= upstream_response.status_code < 600:
            logger.warning(f"Upstream failure detected: status={upstream_response.status_code}")
            await circuit_breaker.record_failure()
        else:
            await circuit_breaker.record_success()

        # Build response to down-stream
        response_headers = dict(upstream_response.headers)
        # Avoid passing content-encoding/length to allow fastapi to handle it automatically if needed
        response_headers.pop("content-encoding", None)
        response_headers.pop("content-length", None)
        
        return Response(
            content=upstream_response.content,
            status_code=upstream_response.status_code,
            headers=response_headers
        )

    except (httpx.RequestError, httpx.TimeoutException) as e:
        logger.error(f"Upstream request failed: {e}")
        await circuit_breaker.record_failure()
        return JSONResponse(
            status_code=502,
            content={"error": "Bad Gateway", "details": str(e)}
        )
