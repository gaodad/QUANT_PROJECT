from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    ch_host: str = Field("localhost", alias="CH_HOST")
    ch_port: int = Field(8123, alias="CH_PORT")  # 默认也给 8123
    ch_user: str = Field("default", alias="CH_USER")
    ch_password: str | None = Field(None, alias="CH_PASSWORD")
    ch_database: str = Field("market_data", alias="CH_DATABASE")
    ch_secure: bool = Field(False, alias="CH_SECURE")

    http_timeout_seconds: float = Field(30.0, alias="HTTP_TIMEOUT_SECONDS")
    http_max_retries: int = Field(5, alias="HTTP_MAX_RETRIES")
    http_backoff_seconds: float = Field(1.2, alias="HTTP_BACKOFF_SECONDS")

    # ✅ v2 正确声明 .env
    model_config = SettingsConfigDict(
        env_file=".env", case_sensitive=False, env_file_encoding="utf-8"
    )

settings = Settings()