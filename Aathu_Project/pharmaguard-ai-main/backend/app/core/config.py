from __future__ import annotations

from functools import cached_property
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment / .env."""

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    database_url: str = Field(default="postgresql+psycopg://postgres:postgres@localhost:5432/pharmaguard")
    supabase_url: str = Field(default="")
    supabase_jwt_secret: str = Field(default="")
    storage_dir: Path = Field(default=Path("./storage"))
    allowed_origins: str = Field(default="http://localhost:5173,http://localhost:8080")
    yolo_weights: str = ""
    classifier_weights: str = ""

    # Local Ollama vision-language model — reads packaging text/fields.
    # Pull a vision model first, e.g.: ollama pull llama3.2-vision
    ollama_host: str = Field(default="http://localhost:11434")
    ollama_vision_model: str = Field(default="llama3.2-vision")
    ollama_timeout_seconds: float = Field(default=120.0)

    @cached_property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    def ensure_storage(self) -> Path:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        (self.storage_dir / "uploads").mkdir(exist_ok=True)
        (self.storage_dir / "reports").mkdir(exist_ok=True)
        return self.storage_dir


settings = Settings()
settings.ensure_storage()
