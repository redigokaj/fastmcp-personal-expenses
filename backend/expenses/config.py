from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ProviderName = Literal["groq", "anthropic", "openai"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_path: Path = Path("data/expenses.db")

    # HS256 needs a secret of at least 32 bytes. There is deliberately no default.
    jwt_secret: str = Field(min_length=32)
    jwt_issuer: str = "expense-tracker"
    jwt_audience: str = "expense-tracker"
    session_ttl_hours: int = 12
    mcp_token_ttl_days: int = 30

    demo_username: str = "alex"
    demo_password: str = Field(min_length=8)

    host: str = "0.0.0.0"
    port: int = 8000
    tunnel_port: int = 8001
    # Where the chat backend reaches the MCP server. Defaults to this same process.
    mcp_url: str | None = None

    llm_provider: ProviderName = "groq"
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-6"
    openai_api_key: str | None = None
    openai_model: str = "gpt-6.3-astra"

    @property
    def resolved_mcp_url(self) -> str:
        return self.mcp_url or f"http://127.0.0.1:{self.port}/mcp"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
