from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    reprofirst_model: str = "claude-sonnet-4-5-20250929"
    github_token: str | None = None
    max_tokens_per_run: int = 400_000
    sandbox_mode: str = "auto"  # "auto" | "docker" | "local"
    sandbox_image: str = "python:3.11-slim"
    install_timeout: int = 180
    test_timeout: int = 60
    runs_dir: Path = Path("runs")
    input_cost_per_mtok: float = 3.0
    output_cost_per_mtok: float = 15.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
