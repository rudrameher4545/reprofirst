from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Active LLM provider & model ("anthropic" | "gemini" | "deepseek")
    reprofirst_provider: str = "anthropic"
    reprofirst_model: str = "claude-sonnet-4-5-20250929"

    # Provider API keys
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    # Optional GitHub token for private issues & --open-pr
    github_token: str | None = None

    # Guardrail budgets & timeouts
    max_tokens_per_run: int = 400_000
    sandbox_mode: str = "auto"  # "auto" | "docker" | "local"
    sandbox_image: str = "python:3.11-slim"
    install_timeout: int = 180
    test_timeout: int = 60
    runs_dir: Path = Path("runs")

    # Fallback token cost estimation (USD per 1M tokens)
    input_cost_per_mtok: float = 3.0
    output_cost_per_mtok: float = 15.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
