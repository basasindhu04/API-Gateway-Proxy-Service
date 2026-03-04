import pytest
import time
from unittest.mock import AsyncMock, patch
from src.services.circuit_breaker import CircuitBreaker, CircuitBreakerState

@pytest.fixture
def breaker():
    breaker = CircuitBreaker("test_service")
    breaker.failure_threshold = 3
    breaker.reset_timeout = 10
    breaker.half_open_success_threshold = 2
    return breaker

@pytest.mark.asyncio
@patch('src.services.circuit_breaker.redis_client')
async def test_circuit_breaker_closed_to_open(mock_redis_client, breaker):
    mock_redis = AsyncMock()
    # Mock HGETALL to simulate failures accumulating
    mock_redis.hgetall.side_effect = [
        {"state": "CLOSED", "failure_count": "0", "success_count": "0", "last_state_change_time": "0"},
        {"state": "CLOSED", "failure_count": "1", "success_count": "0", "last_state_change_time": "0"},
        {"state": "CLOSED", "failure_count": "2", "success_count": "0", "last_state_change_time": "0"}
    ]
    mock_redis_client.get_client.return_value = mock_redis
    
    # 1st failure
    await breaker.record_failure()
    assert mock_redis.hset.call_args[1]['mapping']['failure_count'] == 1
    
    # 2nd failure
    await breaker.record_failure()
    assert mock_redis.hset.call_args[1]['mapping']['failure_count'] == 2

    # 3rd failure - should open
    await breaker.record_failure()
    mapping = mock_redis.hset.call_args[1]['mapping']
    assert mapping['state'] == "OPEN"

@pytest.mark.asyncio
@patch('src.services.circuit_breaker.redis_client')
async def test_circuit_breaker_open_to_half_open(mock_redis_client, breaker):
    mock_redis = AsyncMock()
    
    old_time = time.time() - 15 # 15 seconds ago, timeout is 10
    
    mock_redis.hgetall.return_value = {
        "state": "OPEN", 
        "failure_count": "3", 
        "success_count": "0", 
        "last_state_change_time": str(old_time)
    }
    mock_redis_client.get_client.return_value = mock_redis
    
    allowed = await breaker.check_request_allowed()
    assert allowed == True
    
    mapping = mock_redis.hset.call_args[1]['mapping']
    assert mapping['state'] == "HALF_OPEN"
    assert mapping['success_count'] == 0

@pytest.mark.asyncio
@patch('src.services.circuit_breaker.redis_client')
async def test_circuit_breaker_open_blocks_when_not_timeout(mock_redis_client, breaker):
    mock_redis = AsyncMock()
    
    recent_time = time.time() - 2 # 2 seconds ago, timeout is 10
    
    mock_redis.hgetall.return_value = {
        "state": "OPEN", 
        "failure_count": "3", 
        "success_count": "0", 
        "last_state_change_time": str(recent_time)
    }
    mock_redis_client.get_client.return_value = mock_redis
    
    allowed = await breaker.check_request_allowed()
    assert allowed == False
