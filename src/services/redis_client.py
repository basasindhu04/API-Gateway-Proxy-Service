import redis.asyncio as redis
import logging
from src.config.settings import settings

logger = logging.getLogger(__name__)

class RedisClient:
    def __init__(self):
        self.pool = None

    async def connect(self):
        try:
            self.pool = redis.ConnectionPool.from_url(
                f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}",
                decode_responses=True
            )
            logger.info(f"Connected to Redis at {settings.REDIS_HOST}:{settings.REDIS_PORT}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def disconnect(self):
        if self.pool:
            await self.pool.disconnect()

    def get_client(self) -> redis.Redis:
        if not self.pool:
            raise RuntimeError("Redis client not initialized. Call connect() first.")
        return redis.Redis(connection_pool=self.pool)

redis_client = RedisClient()
