import time
import logging
from enum import Enum
from src.services.redis_client import redis_client
from src.config.settings import settings

logger = logging.getLogger(__name__)

class CircuitBreakerState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"

class CircuitBreakerOpen(Exception):
    pass

class CircuitBreaker:
    def __init__(self, service_name: str = "upstream_service"):
        self.service_name = service_name
        self.key = f"circuit_breaker:{service_name}"
        self.failure_threshold = settings.CIRCUIT_BREAKER_FAILURE_THRESHOLD
        self.reset_timeout = settings.CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS
        self.half_open_success_threshold = settings.CIRCUIT_BREAKER_HALF_OPEN_SUCCESS_THRESHOLD

    async def _get_state_data(self):
        client = redis_client.get_client()
        data = await client.hgetall(self.key)
        if not data:
            return {
                "state": CircuitBreakerState.CLOSED.value,
                "failure_count": 0,
                "success_count": 0,
                "last_state_change_time": time.time()
            }
        
        return {
            "state": data.get("state", CircuitBreakerState.CLOSED.value),
            "failure_count": int(data.get("failure_count", 0)),
            "success_count": int(data.get("success_count", 0)),
            "last_state_change_time": float(data.get("last_state_change_time", 0))
        }

    async def _set_state_data(self, data: dict):
        client = redis_client.get_client()
        # Convert all values to string for HMSET compatibility if using older aioredis,
        # but modern redis-py handles it fine. We'll ensure atomicity generally by doing this quickly.
        # For a truly robust distributed breaker, this would also be a Lua script.
        await client.hset(self.key, mapping=data)

    async def check_request_allowed(self) -> bool:
        """
        Checks if a request is allowed to pass.
        Returns False if circuit is OPEN, True otherwise.
        Transitions OPEN to HALF_OPEN if timeout has elapsed.
        """
        data = await self._get_state_data()
        current_state = data["state"]

        if current_state == CircuitBreakerState.CLOSED.value:
            return True

        if current_state == CircuitBreakerState.OPEN.value:
            current_time = time.time()
            time_since_open = current_time - data["last_state_change_time"]
            
            if time_since_open >= self.reset_timeout:
                logger.info(f"Circuit Breaker transitioning from OPEN to HALF_OPEN for {self.service_name}")
                data["state"] = CircuitBreakerState.HALF_OPEN.value
                data["last_state_change_time"] = current_time
                data["success_count"] = 0
                await self._set_state_data(data)
                return True
            else:
                return False

        if current_state == CircuitBreakerState.HALF_OPEN.value:
            # Let a request through to test
            return True

        return True

    async def record_success(self):
        """Records a successful response from upstream."""
        data = await self._get_state_data()
        
        if data["state"] == CircuitBreakerState.HALF_OPEN.value:
            data["success_count"] += 1
            if data["success_count"] >= self.half_open_success_threshold:
                logger.info(f"Circuit Breaker transitioning from HALF_OPEN to CLOSED for {self.service_name}")
                data["state"] = CircuitBreakerState.CLOSED.value
                data["failure_count"] = 0
                data["success_count"] = 0
                data["last_state_change_time"] = time.time()
            await self._set_state_data(data)
        elif data["state"] == CircuitBreakerState.CLOSED.value and data["failure_count"] > 0:
            # Reset failures on success if in CLOSED state
            data["failure_count"] = 0
            await self._set_state_data(data)

    async def record_failure(self):
        """Records a failure from upstream."""
        data = await self._get_state_data()
        
        if data["state"] == CircuitBreakerState.CLOSED.value:
            data["failure_count"] += 1
            if data["failure_count"] >= self.failure_threshold:
                logger.warning(f"Circuit Breaker transitioning from CLOSED to OPEN for {self.service_name}")
                data["state"] = CircuitBreakerState.OPEN.value
                data["last_state_change_time"] = time.time()
            await self._set_state_data(data)
            
        elif data["state"] == CircuitBreakerState.HALF_OPEN.value:
            logger.warning(f"Circuit Breaker transitioning from HALF_OPEN back to OPEN for {self.service_name}")
            data["state"] = CircuitBreakerState.OPEN.value
            data["last_state_change_time"] = time.time()
            await self._set_state_data(data)

circuit_breaker = CircuitBreaker()
