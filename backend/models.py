from typing import Any, Literal
from pydantic import BaseModel, Field


RunStatus = Literal[
    "FIXED",
    "NOT_REPRODUCED",
    "REPRODUCED_NOT_FIXED",
    "ABORTED_TEST_TAMPERED",
    "ERROR",
]

ProviderId = Literal["anthropic", "gemini", "deepseek"]


class RunRequest(BaseModel):
    repo: str = Field(..., description="Demo repo name, local path, or GitHub repo URL")
    issue_text: str | None = Field(default=None, description="Raw bug report or stack trace")
    issue_url: str | None = Field(default=None, description="GitHub issue URL")
    provider: ProviderId | None = Field(default=None, description="Optional LLM provider override")
    model: str | None = Field(default=None, description="Optional model ID override")


class DemoReplayRequest(BaseModel):
    repo: str = Field(default="shopping_cart", description="Demo repo name to simulate")


class RunStartResponse(BaseModel):
    run_id: str


class DemoRepoInfo(BaseModel):
    name: str
    title: str
    bug_type: str
    issue: str


class ProviderKeyStatus(BaseModel):
    configured: bool
    masked: str = ""


class ModelOption(BaseModel):
    id: str
    label: str
    in_mtok: float
    out_mtok: float


class ProviderInfo(BaseModel):
    id: ProviderId
    label: str
    env_var: str
    default_model: str
    configured: bool
    masked_key: str = ""
    models: list[ModelOption]


class SettingsResponse(BaseModel):
    provider: ProviderId
    model: str
    sandbox_mode: str
    max_tokens_per_run: int
    deepseek_base_url: str
    github_token_configured: bool
    github_token_masked: str = ""
    docker_available: bool
    providers: list[ProviderInfo]


class SettingsUpdateRequest(BaseModel):
    provider: ProviderId | None = None
    model: str | None = None
    sandbox_mode: Literal["auto", "docker", "local"] | None = None
    max_tokens_per_run: int | None = Field(default=None, ge=10_000, le=5_000_000)
    anthropic_api_key: str | None = None
    gemini_api_key: str | None = None
    deepseek_api_key: str | None = None
    deepseek_base_url: str | None = None
    github_token: str | None = None
    persist_to_env: bool = True


class ConnectionTestRequest(BaseModel):
    provider: ProviderId
    model: str | None = None
    api_key: str | None = None


class ConnectionTestResponse(BaseModel):
    ok: bool
    latency_ms: int
    message: str


class HealthResponse(BaseModel):
    status: str
    provider: ProviderId
    model: str
    sandbox_mode: str
    docker_available: bool
    api_key_configured: bool
    providers_configured: dict[str, bool]


class TokenUsage(BaseModel):
    input: int = 0
    output: int = 0
    total: int = 0
    estimated_cost_usd: float = 0.0


class SuiteSummary(BaseModel):
    passed: int
    failed: int = 0
    baseline_passed: int
    new_failures: list[str] = Field(default_factory=list)


class RunReport(BaseModel):
    run_id: str
    status: RunStatus
    elapsed_seconds: float = 0.0
    sandbox_backend: str = "docker"
    provider: str = "anthropic"
    model: str = ""
    tokens: TokenUsage = Field(default_factory=TokenUsage)
    repro_test_path: str | None = None
    repro_test: str | None = None
    repro_test_hash: str | None = None
    red_output: str | None = None
    green_output: str | None = None
    diff: str | None = None
    suite: SuiteSummary | None = None
    fix_summary: str | None = None
    why: str | None = None
    understanding: dict[str, Any] | None = None
    location: dict[str, Any] | None = None
