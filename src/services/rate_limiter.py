import time
from src.services.redis_client import redis_client
from src.config.settings import settings
import logging

logger = logging.getLogger(__name__)

# Lua script for atomic check-and-consume of tokens.
# KEYS[1]: rate_limit:{client_ip}
# ARGV[1]: capacity
# ARGV[2]: refill_rate
# ARGV[3]: current_timestamp
# Returns: remaining tokens, or -1 if rate limited. Also returns time until next refill if limited.
TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local current_time = tonumber(ARGV[3])

local bucket = redis.call("HMGET", key, "tokens", "last_refill_time")
local tokens = tonumber(bucket[1])
local last_refill_time = tonumber(bucket[2])

if not tokens then
    tokens = capacity
    last_refill_time = current_time
end

local time_passed = math.max(0, current_time - last_refill_time)
local new_tokens_to_add = math.floor(time_passed * refill_rate)

tokens = math.min(capacity, tokens + new_tokens_to_add)

if new_tokens_to_add > 0 then
    last_refill_time = current_time
end

local result = -1
local retry_after = 0

if tokens > 0 then
    tokens = tokens - 1
    result = tokens
else
    -- Calculate retry after based on when the next token will be available
    retry_after = math.ceil(1 / refill_rate)
end

redis.call("HMSET", key, "tokens", tokens, "last_refill_time", last_refill_time)
-- Expire the key if inactive to save memory
redis.call("EXPIRE", key, math.ceil(capacity / refill_rate) + 60)

return {result, retry_after}
"""

class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after
        super().__init__(f"Too many requests. Retry after {retry_after} seconds.")

class RateLimiter:
    def __init__(self):
        self.capacity = settings.RATE_LIMIT_CAPACITY
        self.refill_rate = settings.RATE_LIMIT_REFILL_RATE
        self._script_sha = None

    async def _load_script(self):
        client = redis_client.get_client()
        self._script_sha = await client.script_load(TOKEN_BUCKET_LUA)

    async def check_rate_limit(self, client_ip: str):
        client = redis_client.get_client()
        if not self._script_sha:
            await self._load_script()
            
        key = f"rate_limit:{client_ip}"
        current_time = time.time()
        
        try:
            result = await client.evalsha(
                self._script_sha,
                1,
                key,
                self.capacity,
                self.refill_rate,
                current_time
            )
            
            remaining_tokens, retry_after = result
            
            if remaining_tokens == -1:
                logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                raise RateLimitExceeded(retry_after)
                
            return remaining_tokens
        except redis.exceptions.NoScriptError:
            # Script was flushed from Redis, reload and retry
            await self._load_script()
            return await self.check_rate_limit(client_ip)

rate_limiter = RateLimiter()
