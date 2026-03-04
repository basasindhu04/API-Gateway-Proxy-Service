import pytest
from unittest.mock import AsyncMock, patch
from src.services.rate_limiter import RateLimiter, RateLimitExceeded

@pytest.fixture
def limiter():
    limiter = RateLimiter()
    limiter.capacity = 5
    limiter.refill_rate = 1
    return limiter

@pytest.mark.asyncio
@patch('src.services.rate_limiter.redis_client')
async def test_rate_limiter_allows_request(mock_redis_client, limiter):
    mock_redis = AsyncMock()
    mock_redis.script_load.return_value = "dummy_sha"
    mock_redis.evalsha.return_value = (4, 0) # 4 tokens remaining, 0 retry after
    mock_redis_client.get_client.return_value = mock_redis
    
    # Needs script load
    tokens = await limiter.check_rate_limit("127.0.0.1")
    assert tokens == 4
    
    # Doesn't need script load next time
    tokens = await limiter.check_rate_limit("127.0.0.1")
    assert tokens == 4
    assert mock_redis.script_load.call_count == 1

@pytest.mark.asyncio
@patch('src.services.rate_limiter.redis_client')
async def test_rate_limiter_blocks_request(mock_redis_client, limiter):
    mock_redis = AsyncMock()
    mock_redis.script_load.return_value = "dummy_sha"
    mock_redis.evalsha.return_value = (-1, 2) # Blocked, retry in 2s
    mock_redis_client.get_client.return_value = mock_redis
    
    with pytest.raises(RateLimitExceeded) as exc_info:
        await limiter.check_rate_limit("127.0.0.1")
        
    assert exc_info.value.retry_after == 2
