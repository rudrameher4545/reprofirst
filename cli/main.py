import json
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from backend.agent.orchestrator import run as run_pipeline
from backend.agent.providers import PROVIDER_CATALOG, SUPPORTED_PROVIDERS, get_api_key, is_key_set
from backend.config import settings
from backend.demo_replay import DEMO_SCRIPTS, make_demo_phase_runner
from backend.events import EventBus
from backend.ingest.github import clone_repo, fetch_issue
from backend.sandbox.docker_runner import is_docker_available

app = typer.Typer(
    name="reprofirst",
    help="ReproFirst — Don't trust the AI patch. Watch the test go red, then green.",
    add_completion=False,
)
con = Console()

COLORS = {
    "SETUP": "white",
    "UNDERSTAND": "cyan",
    "LOCATE": "blue",
    "REPRODUCE": "magenta",
    "VERIFY_RED": "red",
    "FIX": "yellow",
    "VERIFY_GREEN": "green",
}


def printer(ev: dict[str, Any]) -> None:
    t = ev["type"]
    if t == "run_started":
        con.print(
            Panel(
                f"Run ID: [bold]{ev['run_id']}[/]   "
                f"Provider: [bold]{ev.get('provider', settings.reprofirst_provider)}/{ev.get('model', settings.reprofirst_model)}[/]   "
                f"Sandbox: [bold]{ev.get('sandbox_backend', 'auto')}[/]",
                title="ReproFirst",
                border_style="cyan",
            )
        )
    elif t == "baseline":
        con.print(
            f"  [dim]Baseline suite:[/] [green]{ev.get('passed', 0)} passed[/], "
            f"[red]{ev.get('failed', 0)} failed[/]"
        )
    elif t == "phase_started":
        c = COLORS.get(ev["phase"], "white")
        suffix = f" (attempt {ev['attempt']})" if ev.get("attempt") else ""
        con.rule(f"[bold {c}]{ev['phase']}[/]{suffix}")
    elif t == "agent_thought":
        con.print(f"[dim]💭 {ev['text']}[/]")
    elif t == "tool_call":
        con.print(f"  → [bold]{ev['tool']}[/] [dim]{json.dumps(ev['args'])[:120]}[/]")
    elif t == "file_written":
        con.print(f"  [magenta]Wrote {ev['path']}:[/]")
        con.print(Syntax(ev["content"], "python", theme="monokai", line_numbers=True))
    elif t == "test_locked":
        con.print(
            Panel(
                f"Locked [bold]{ev['path']}[/]\nSHA-256: [dim]{ev.get('sha256', '')}[/]",
                title="HASH LOCK ENGAGED",
                border_style="red",
            )
        )
    elif t == "test_result" and ev.get("status"):
        status = ev["status"]
        style = {
            "red": "bold white on red",
            "green": "bold white on green",
            "invalid": "bold black on yellow",
        }.get(status, "bold yellow")
        body = f"{status.upper()}   passed={ev.get('passed', 0)}  failed={ev.get('failed', 0)}"
        if ev.get("reason"):
            body += f"\n{ev['reason']}"
        con.print(Panel(body, style=style))
    elif t == "run_finished":
        con.rule(f"[bold]RESULT: {ev['status']}[/]")
        if ev.get("diff"):
            con.print(Syntax(ev["diff"], "diff", theme="monokai"))
        tokens = ev.get("tokens") or {}
        con.print(
            f"[bold]Elapsed:[/] {ev.get('elapsed_seconds', 0)}s  |  "
            f"[bold]Tokens:[/] {tokens.get('input', 0):,} in / {tokens.get('output', 0):,} out  |  "
            f"[bold]Est. cost:[/] ${tokens.get('estimated_cost_usd', 0):.4f}"
        )
        if ev.get("run_id"):
            con.print(f"[dim]Proof report saved to runs/{ev['run_id']}/report.json[/]")


@app.command()
def run(
    issue: str = typer.Option(..., "--issue", "-i", help="GitHub issue URL or local ISSUE.md path"),
    repo: str = typer.Option(..., "--repo", "-r", help="GitHub repo URL, local path, or demo name"),
    provider: str = typer.Option(
        None, "--provider", "-p", help="LLM provider override: anthropic, gemini, or deepseek"
    ),
    model: str = typer.Option(None, "--model", "-m", help="Model ID override"),
    open_pr: bool = typer.Option(False, "--open-pr", help="Open a GitHub PR if the run reaches FIXED"),
    sandbox_mode: str = typer.Option(
        None, "--sandbox", help="Override SANDBOX_MODE (auto, docker, or local)"
    ),
    demo_replay: bool = typer.Option(
        False,
        "--demo-replay",
        help="Use deterministic scripted agent steps with REAL sandbox pytest execution (no API key needed)",
    ),
) -> None:
    """Reproduce a bug with a failing test (RED), lock it, fix the code, and prove GREEN."""
    demo_dir = Path("demo_repos")
    if repo.startswith("http://") or repo.startswith("https://"):
        repo_path = clone_repo(repo)
    elif (demo_dir / repo).is_dir():
        repo_path = (demo_dir / repo).resolve()
    else:
        repo_path = Path(repo).resolve()

    if not repo_path.is_dir():
        con.print(f"[red]Repository not found:[/] {repo}")
        raise typer.Exit(code=1)

    if issue.startswith("http://") or issue.startswith("https://"):
        issue_text = fetch_issue(issue)
    else:
        issue_path = Path(issue)
        if not issue_path.is_file():
            con.print(f"[red]Issue file not found:[/] {issue}")
            raise typer.Exit(code=1)
        issue_text = issue_path.read_text(encoding="utf-8")

    active_provider = (provider or settings.reprofirst_provider).lower()
    if active_provider not in SUPPORTED_PROVIDERS:
        con.print(f"[red]Unsupported provider:[/] {active_provider}. Choose from: {', '.join(SUPPORTED_PROVIDERS)}")
        raise typer.Exit(code=1)
    active_model = model or (
        PROVIDER_CATALOG[active_provider]["default_model"]
        if provider and not model
        else settings.reprofirst_model
    )

    bus = EventBus()
    bus.subscribe(printer)

    phase_runner = None
    if demo_replay:
        demo_name = repo_path.name
        if demo_name not in DEMO_SCRIPTS:
            con.print(f"[red]--demo-replay only supports demo repos: {', '.join(DEMO_SCRIPTS)}[/]")
            raise typer.Exit(code=1)
        phase_runner = make_demo_phase_runner(demo_name, step_delay=0.25)

    kwargs: dict[str, Any] = {
        "sandbox_mode": sandbox_mode,
        "provider": active_provider,
        "model": active_model,
    }
    if phase_runner is not None:
        kwargs["phase_runner"] = phase_runner

    report = run_pipeline(issue_text, repo_path, bus, **kwargs)

    if open_pr and report["status"] == "FIXED":
        from backend.ingest.github import open_pr as do_pr

        pr_url = do_pr(repo, report, repo_path)
        con.print(f"[bold green]PR opened:[/] {pr_url}")

    if report["status"] != "FIXED":
        raise typer.Exit(code=1)


@app.command()
def demos() -> None:
    """List bundled demo repositories and example commands."""
    demo_dir = Path("demo_repos")
    table = Table(title="Bundled Demo Repositories")
    table.add_column("Repo", style="cyan", no_wrap=True)
    table.add_column("Issue Summary", style="white")
    table.add_column("CLI Command", style="green")

    for p in sorted(demo_dir.iterdir()):
        issue_file = p / "ISSUE.md"
        if not issue_file.exists():
            continue
        first_line = issue_file.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        cmd = f"reprofirst run --issue demo_repos/{p.name}/ISSUE.md --repo demo_repos/{p.name}"
        table.add_row(p.name, first_line, cmd)
    con.print(table)


@app.command()
def check() -> None:
    """Check environment readiness (LLM providers, sandbox backend, demo repos)."""
    docker_ok = is_docker_available()

    table = Table(title="ReproFirst Environment Check")
    table.add_column("Check", style="cyan")
    table.add_column("Status")
    table.add_column("Details", style="dim")

    table.add_row(
        "Active Provider",
        "[green]OK[/]",
        f"{settings.reprofirst_provider} / {settings.reprofirst_model}",
    )
    for pid in SUPPORTED_PROVIDERS:
        meta = PROVIDER_CATALOG[pid]
        ok = is_key_set(get_api_key(pid))
        table.add_row(
            meta["label"],
            "[green]CONFIGURED[/]" if ok else "[yellow]NOT SET[/]",
            f"{meta['env_var']} (default: {meta['default_model']})",
        )
    table.add_row(
        "Docker Sandbox",
        "[green]AVAILABLE[/]" if docker_ok else "[yellow]UNAVAILABLE[/]",
        f"SANDBOX_MODE={settings.sandbox_mode} (image: {settings.sandbox_image})",
    )
    demo_count = (
        len([p for p in Path("demo_repos").iterdir() if (p / "ISSUE.md").exists()])
        if Path("demo_repos").exists()
        else 0
    )
    table.add_row(
        "Demo Repos",
        "[green]OK[/]" if demo_count == 3 else "[red]MISSING[/]",
        f"{demo_count}/3 ready in demo_repos/",
    )
    con.print(table)


if __name__ == "__main__":
    app()
