from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    redis_url: str | None = None
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str | None = None
    redis_timeout: float = 1.0
    redis_connect_timeout: float = 0.5
    redis_retries: int = 1
    redis_max_connections: int = 100
    redis_pool_timeout: float = 5.0

    idempotency_ttl: int = 86400
    idempotency_lock_ttl: int = 300

    circuit_breaker_fail_max: int = 5
    circuit_breaker_timeout: int = 60

settings = Settings()
