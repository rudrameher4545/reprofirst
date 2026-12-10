from typing import Any, Literal
from pydantic import BaseModel, Field


RunStatus = Literal[
    "FIXED",
    "NOT_REPRODUCED",
    "REPRODUCED_NOT_FIXED",
    "ABORTED_TEST_TAMPERED",
    "ERROR",
]


class RunRequest(BaseModel):
    repo: str = Field(..., description="Demo repo name, local path, or GitHub repo URL")
    issue_text: str | None = Field(default=None, description="Raw bug report or stack trace")
    issue_url: str | None = Field(default=None, description="GitHub issue URL")


class DemoReplayRequest(BaseModel):
    repo: str = Field(default="shopping_cart", description="Demo repo name to simulate")


class RunStartResponse(BaseModel):
    run_id: str


class DemoRepoInfo(BaseModel):
    name: str
    title: str
    bug_type: str
    issue: str


class HealthResponse(BaseModel):
    status: str
    sandbox_mode: str
    docker_available: bool
    api_key_configured: bool
    model: str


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
