from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./meridian.db"
    readonly_database_url: str = ""
    readonly_password: str = ""
    jwt_secret: str = ""
    demo_password: str = ""
    llm_provider: str = "deterministic"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = ""
    llm_model: str = ""
    embedding_provider: str = "hash"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    cors_origin: str = "http://localhost:3000"
    max_steps: int = 12
    investigation_timeout: int = 90


@lru_cache
def settings() -> Settings:
    return Settings()
