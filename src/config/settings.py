from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PORT: int = 5000
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    UPSTREAM_URL: str = "http://upstream-service:5001"
    
    RATE_LIMIT_CAPACITY: int = 100
    RATE_LIMIT_REFILL_RATE: int = 10
    
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS: int = 30
    CIRCUIT_BREAKER_HALF_OPEN_SUCCESS_THRESHOLD: int = 2

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
