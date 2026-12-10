import asyncio
import json
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from sse_starlette.sse import EventSourceResponse

from backend.agent.orchestrator import run as run_pipeline
from backend.config import settings
from backend.demo_replay import DEMO_SCRIPTS, make_demo_phase_runner
from backend.events import EventBus
from backend.ingest.github import clone_repo, fetch_issue
from backend.models import (
    DemoReplayRequest,
    DemoRepoInfo,
    HealthResponse,
    RunRequest,
    RunStartResponse,
)
from backend.sandbox.docker_runner import is_docker_available

app = FastAPI(
    title="ReproFirst API",
    description="Don't trust the AI patch. Watch the test go red, then green.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

RUNS: dict[str, dict[str, Any]] = {}
DEMO_DIR = Path("demo_repos")

DEMO_META: dict[str, dict[str, str]] = {
    "shopping_cart": {
        "title": "Shopping Cart (Main Demo)",
        "bug_type": "Double coupon discount",
    },
    "date_utils": {
        "title": "Date Utils",
        "bug_type": "Cross-month off-by-one",
    },
    "csv_parser": {
        "title": "CSV Parser",
        "bug_type": "Stack trace / quoted commas",
    },
}


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        sandbox_mode=settings.sandbox_mode,
        docker_available=is_docker_available(),
        api_key_configured=bool(
            settings.anthropic_api_key and not settings.anthropic_api_key.startswith("sk-ant-your")
        ),
        model=settings.reprofirst_model,
    )


@app.get("/api/demo-repos", response_model=list[DemoRepoInfo])
def demo_repos() -> list[DemoRepoInfo]:
    if not DEMO_DIR.exists():
        return []
    # Put shopping_cart first (recommended main demo)
    order = ["shopping_cart", "date_utils", "csv_parser"]
    entries = [p for p in DEMO_DIR.iterdir() if p.is_dir() and (p / "ISSUE.md").exists()]
    entries.sort(key=lambda p: (order.index(p.name) if p.name in order else 99, p.name))
    out: list[DemoRepoInfo] = []
    for p in entries:
        meta = DEMO_META.get(p.name, {"title": p.name, "bug_type": "Planted bug"})
        out.append(
            DemoRepoInfo(
                name=p.name,
                title=meta["title"],
                bug_type=meta["bug_type"],
                issue=(p / "ISSUE.md").read_text(encoding="utf-8"),
            )
        )
    return out


def _launch_background_run(
    issue_text: str,
    repo_path: Path,
    phase_runner=None,
) -> str:
    run_id = uuid.uuid4().hex[:8]
    loop = asyncio.get_running_loop()
    state: dict[str, Any] = {
        "bus": EventBus(),
        "queues": [],
        "report": None,
        "lock": threading.Lock(),
    }

    def fanout(ev: dict[str, Any]) -> None:
        with state["lock"]:
            queues = list(state["queues"])
        for q in queues:
            loop.call_soon_threadsafe(q.put_nowait, ev)

    state["bus"].subscribe(fanout)
    RUNS[run_id] = state

    def worker() -> None:
        try:
            kwargs: dict[str, Any] = {"run_id": run_id}
            if phase_runner is not None:
                kwargs["phase_runner"] = phase_runner
            state["report"] = run_pipeline(issue_text, repo_path, state["bus"], **kwargs)
        except Exception as exc:
            state["bus"].emit("run_finished", run_id=run_id, status="ERROR", why=str(exc))

    threading.Thread(target=worker, daemon=True, name=f"reprofirst-{run_id}").start()
    return run_id


@app.post("/api/runs", response_model=RunStartResponse)
async def start_run(req: RunRequest) -> RunStartResponse:
    issue = (req.issue_text or "").strip()
    if not issue and req.issue_url:
        try:
            issue = fetch_issue(req.issue_url)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to fetch GitHub issue: {exc}") from exc
    if not issue:
        raise HTTPException(status_code=400, detail="Either issue_text or issue_url is required")

    repo_spec = req.repo.strip()
    if repo_spec.startswith("http://") or repo_spec.startswith("https://"):
        try:
            repo_path = clone_repo(repo_spec)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to clone repository: {exc}") from exc
    elif (DEMO_DIR / repo_spec).is_dir():
        repo_path = (DEMO_DIR / repo_spec).resolve()
    elif Path(repo_spec).is_dir():
        repo_path = Path(repo_spec).resolve()
    else:
        raise HTTPException(status_code=400, detail=f"Repository not found: {repo_spec}")

    run_id = _launch_background_run(issue, repo_path)
    return RunStartResponse(run_id=run_id)


@app.post("/api/runs/demo-replay", response_model=RunStartResponse)
async def start_demo_replay(req: DemoReplayRequest) -> RunStartResponse:
    """Run the real orchestrator, sandbox, guardrails, and pytest using scripted agent steps.

    Allows demonstrating the genuine RED -> GREEN execution flow offline or without an API key.
    """
    if req.repo not in DEMO_SCRIPTS:
        raise HTTPException(
            status_code=400,
            detail=f"Demo replay supports: {', '.join(sorted(DEMO_SCRIPTS))}",
        )
    repo_path = (DEMO_DIR / req.repo).resolve()
    issue_file = repo_path / "ISSUE.md"
    if not issue_file.exists():
        raise HTTPException(status_code=404, detail=f"Demo repo not found: {req.repo}")

    issue = issue_file.read_text(encoding="utf-8")
    runner = make_demo_phase_runner(req.repo, step_delay=0.55)
    run_id = _launch_background_run(issue, repo_path, phase_runner=runner)
    return RunStartResponse(run_id=run_id)


@app.get("/api/runs/{run_id}/events")
async def events(run_id: str) -> EventSourceResponse:
    state = RUNS.get(run_id)
    if not state:
        raise HTTPException(status_code=404, detail="Run not found")

    q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    with state["lock"]:
        history_snapshot = list(state["bus"].history)
        state["queues"].append(q)
    for ev in history_snapshot:
        q.put_nowait(ev)

    async def gen():
        try:
            while True:
                ev = await q.get()
                yield {"event": ev["type"], "data": json.dumps(ev, default=str)}
                if ev["type"] == "run_finished":
                    break
        finally:
            with state["lock"]:
                if q in state["queues"]:
                    state["queues"].remove(q)

    return EventSourceResponse(gen())


@app.get("/api/runs/{run_id}/report")
def report(run_id: str) -> dict[str, Any]:
    p = settings.runs_dir / run_id / "report.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail="Report not found yet")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/runs/{run_id}/report.md", response_class=PlainTextResponse)
def report_md(run_id: str) -> str:
    r = report(run_id)
    tokens = r.get("tokens") or {}
    suite = r.get("suite") or {}
    repro_path = r.get("repro_test_path") or "tests/test_reprofirst.py"
    lines = [
        f"# ReproFirst Proof Report — `{r['status']}`",
        "",
        "> **Don't trust the AI patch. Watch the test go red, then green.**",
        "",
        "## Summary",
        f"- **Run ID:** `{r['run_id']}`",
        f"- **Status:** `{r['status']}`",
        f"- **Elapsed:** {r.get('elapsed_seconds', 0)}s",
        f"- **Sandbox:** `{r.get('sandbox_backend', 'unknown')}`",
        f"- **Tokens:** {tokens.get('input', 0):,} in / {tokens.get('output', 0):,} out (est. ${tokens.get('estimated_cost_usd', 0):.4f})",
    ]
    if r.get("repro_test_hash"):
        lines.append(f"- **Locked Test SHA-256:** `{r['repro_test_hash']}`")
    if suite:
        lines.append(
            f"- **Regression Suite:** {suite.get('passed', 0)} passed "
            f"(baseline: {suite.get('baseline_passed', 0)}), "
            f"{len(suite.get('new_failures', []))} new failures"
        )
    if r.get("fix_summary"):
        lines.extend(["", "## Root Cause & Fix Summary", r["fix_summary"]])
    if r.get("repro_test"):
        lines.extend(["", f"## Locked Reproduction Test (`{repro_path}`)", "```python", r["repro_test"].rstrip(), "```"])
    if r.get("red_output"):
        lines.extend(["", "## RED Output (Before Fix)", "```text", r["red_output"].rstrip(), "```"])
    if r.get("diff"):
        lines.extend(["", "## Patch Diff", "```diff", r["diff"].rstrip(), "```"])
    if r.get("green_output"):
        lines.extend(["", "## GREEN Output (After Fix)", "```text", r["green_output"].rstrip(), "```"])
    if r.get("why"):
        lines.extend(["", "## Notes", r["why"]])
    return "\n".join(lines) + "\n"
