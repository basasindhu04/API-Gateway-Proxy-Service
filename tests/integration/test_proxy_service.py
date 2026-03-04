import pytest
from httpx import AsyncClient
from src.main import app
from src.services.rate_limiter import rate_limiter
from src.services.circuit_breaker import circuit_breaker

# Tests in integration folder would usually test against actual redis
# But for simplicity, we mock internal services to isolate proxy behavior
# in a unit-style integration context. Real integration uses test scripts with Docker Compose.

@pytest.mark.asyncio
async def test_health_check():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
