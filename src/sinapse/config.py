"""Application configuration loaded from environment variables."""

from __future__ import annotations

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for Sinapse discovery and LLM analysis.

    Credentials use ``SecretStr`` so they are never accidentally serialized or logged.
    """

    model_config = SettingsConfigDict(env_prefix="SINAPSE_", env_file=".env", extra="ignore")

    # SSH / Netmiko settings
    ssh_username: str = Field(default="readonly")
    ssh_password: SecretStr = Field(default=SecretStr(""))
    ssh_port: int = Field(default=22)
    ssh_timeout: int = Field(default=15)
    device_type: str = Field(default="linux")

    # Crawl guardrails
    max_depth: int = Field(default=3, ge=0, le=20)
    max_devices: int = Field(default=50, ge=1, le=500)
    allowed_cidrs: list[str] = Field(default_factory=lambda: ["172.20.20.0/24", "10.0.0.0/8"])

    # LLM settings (free-first defaults: mock or local Ollama)
    llm_provider: str = Field(default="mock")  # "mock" | "ollama" | "gemini"
    llm_model: str = Field(default="llama3.2")
    ollama_base_url: str = Field(default="http://localhost:11434")
    gemini_api_key: SecretStr = Field(default=SecretStr(""))
