import difflib
import json
import time
from pathlib import Path
from typing import Any

from backend.agent import prompts as P
from backend.agent.guardrails import (
    all_tests_hash,
    check_test_tampering,
    file_hash,
    new_failures,
    verify_red_mechanical,
)
from backend.agent.loop import Budget, run_phase
from backend.agent.tools import ToolContext
from backend.config import settings
from backend.events import EventBus
from backend.sandbox.docker_runner import Sandbox, TestResult

MAX_REPRO = 4
MAX_FIX = 5


def run(
    issue_text: str,
    repo_path: Path,
    bus: EventBus,
    run_id: str | None = None,
    sandbox_mode: str | None = None,
    runs_dir: Path | None = None,
    provider: str | None = None,
    model: str | None = None,
    phase_runner=run_phase,
) -> dict[str, Any]:
    """Execute the deterministic 8-phase ReproFirst state machine."""
    started = time.time()
    active_provider = (provider or settings.reprofirst_provider).lower()
    active_model = model or settings.reprofirst_model
    budget = Budget(provider=active_provider, model=active_model)
    sb = Sandbox(repo_path, run_id=run_id, mode=sandbox_mode, runs_dir=runs_dir)
    bus.emit(
        "run_started",
        run_id=sb.run_id,
        sandbox_backend=sb.backend,
        provider=active_provider,
        model=active_model,
    )
    ctx = ToolContext(sandbox=sb, phase="SETUP")

    understanding: dict[str, Any] | None = None
    location: dict[str, Any] | None = None

    try:
        bus.emit("phase_started", phase="SETUP")
        sb.start()
        sb.install()
        baseline = sb.run_tests()
        baseline_test_hashes = all_tests_hash(sb.workspace)
        bus.emit(
            "baseline",
            passed=baseline.passed,
            failed=baseline.failed,
            failing=baseline.failing_tests,
            sandbox_backend=sb.backend,
        )
        bus.emit("phase_done", phase="SETUP", result={"passed": baseline.passed, "failed": baseline.failed})

        # 1. UNDERSTAND
        ctx.phase = "UNDERSTAND"
        bus.emit("phase_started", phase=ctx.phase)
        understanding = phase_runner(
            ctx, bus, budget, P.UNDERSTAND, P.u_understand(issue_text), P.S_UNDERSTAND
        )
        bus.emit("phase_done", phase=ctx.phase, result=understanding)

        # 2. LOCATE
        ctx.phase = "LOCATE"
        bus.emit("phase_started", phase=ctx.phase)
        location = phase_runner(
            ctx, bus, budget, P.LOCATE, P.u_locate(issue_text, understanding), P.S_LOCATE
        )
        bus.emit("phase_done", phase=ctx.phase, result=location)

        # 3 & 4. REPRODUCE <-> VERIFY_RED retry loop
        feedback = ""
        red: TestResult | None = None
        for attempt in range(1, MAX_REPRO + 1):
            ctx.phase = "REPRODUCE"
            bus.emit("phase_started", phase=ctx.phase, attempt=attempt)
            repro_submit = phase_runner(
                ctx,
                bus,
                budget,
                P.REPRODUCE,
                P.u_reproduce(issue_text, understanding, location, feedback),
                P.S_REPRODUCE,
            )
            bus.emit("phase_done", phase=ctx.phase, result=repro_submit)

            ctx.phase = "VERIFY_RED"
            bus.emit("phase_started", phase=ctx.phase, attempt=attempt)
            if not ctx.repro_test_path or not (sb.workspace / ctx.repro_test_path).exists():
                feedback = "No reproduction test file was written via write_test_file."
                bus.emit("test_result", phase="VERIFY_RED", status="invalid", passed=0, failed=0, reason=feedback)
                continue

            red = sb.run_tests(ctx.repro_test_path)
            ok, why = verify_red_mechanical(red)
            if ok:
                test_code = (sb.workspace / ctx.repro_test_path).read_text(encoding="utf-8")
                verdict = phase_runner(
                    ctx,
                    bus,
                    budget,
                    P.VERIFY_RED,
                    P.u_verify_red(issue_text, red.output, test_code),
                    P.S_VERIFY_RED,
                    max_turns=6,
                )
                ok = bool(verdict.get("matches_issue"))
                why = str(verdict.get("reason", ""))

            bus.emit(
                "test_result",
                phase="VERIFY_RED",
                status="red" if ok else "invalid",
                passed=red.passed,
                failed=red.failed,
                output=red.output,
                reason=why,
            )
            if ok:
                bus.emit("phase_done", phase="VERIFY_RED", result={"matches_issue": True, "reason": why})
                break
            feedback = f"Attempt {attempt} rejected: {why}\nPytest output:\n{red.output[-3000:]}"
        else:
            return finish(
                bus,
                sb,
                budget,
                "NOT_REPRODUCED",
                started=started,
                ctx=ctx,
                red=red,
                feedback=feedback,
                understanding=understanding,
                location=location,
            )

        assert ctx.repro_test_path is not None
        assert red is not None

        # 5. LOCK (SHA-256 hash lock on repro test + snapshot of all existing tests)
        locked_hash = file_hash(sb.workspace / ctx.repro_test_path)
        bus.emit("test_locked", path=ctx.repro_test_path, sha256=locked_hash)

        # 6 & 7. FIX <-> VERIFY_GREEN retry loop
        feedback = ""
        fix_summary = ""
        for attempt in range(1, MAX_FIX + 1):
            ctx.phase = "FIX"
            bus.emit("phase_started", phase=ctx.phase, attempt=attempt)
            fix_res = phase_runner(
                ctx,
                bus,
                budget,
                P.FIX,
                P.u_fix(issue_text, location, ctx.repro_test_path, red.output, feedback),
                P.S_FIX,
            )
            fix_summary = str(fix_res.get("summary", ""))
            bus.emit("phase_done", phase=ctx.phase, result=fix_res)

            ctx.phase = "VERIFY_GREEN"
            bus.emit("phase_started", phase=ctx.phase, attempt=attempt)

            # Enforce tamper detection on BOTH locked repro test and pre-existing tests
            tampered, tamper_reason = check_test_tampering(
                sb.workspace, baseline_test_hashes, ctx.repro_test_path, locked_hash
            )
            if tampered:
                bus.emit(
                    "test_result",
                    phase="VERIFY_GREEN",
                    status="invalid",
                    passed=0,
                    failed=0,
                    reason=tamper_reason,
                )
                return finish(
                    bus,
                    sb,
                    budget,
                    "ABORTED_TEST_TAMPERED",
                    started=started,
                    ctx=ctx,
                    red=red,
                    locked_hash=locked_hash,
                    feedback=tamper_reason,
                    understanding=understanding,
                    location=location,
                )

            green = sb.run_tests(ctx.repro_test_path)
            full = sb.run_tests()
            regress = new_failures(baseline, full)
            is_green = green.exit_code == 0 and not regress

            bus.emit(
                "test_result",
                phase="VERIFY_GREEN",
                status="green" if is_green else "red",
                passed=full.passed,
                failed=full.failed,
                baseline_passed=baseline.passed,
                new_failures=regress,
                output=green.output,
                reason=(
                    f"{full.passed} passed, 0 new failures"
                    if is_green
                    else ("Repro test still failing" if green.exit_code != 0 else f"New regressions: {regress}")
                ),
            )
            if is_green:
                bus.emit(
                    "phase_done",
                    phase="VERIFY_GREEN",
                    result={"passed": full.passed, "new_failures": []},
                )
                return finish(
                    bus,
                    sb,
                    budget,
                    "FIXED",
                    started=started,
                    repo_path=repo_path,
                    ctx=ctx,
                    red=red,
                    green=green,
                    full=full,
                    baseline=baseline,
                    locked_hash=locked_hash,
                    fix_summary=fix_summary,
                    understanding=understanding,
                    location=location,
                )

            if green.exit_code != 0:
                feedback = f"Reproduction test still fails:\n{green.output[-2000:]}"
            else:
                feedback = f"Fix introduced regressions in existing tests: {regress}\n{full.output[-2000:]}"

        return finish(
            bus,
            sb,
            budget,
            "REPRODUCED_NOT_FIXED",
            started=started,
            ctx=ctx,
            red=red,
            locked_hash=locked_hash,
            feedback=feedback,
            understanding=understanding,
            location=location,
        )
    finally:
        sb.stop()


def make_diff(repo_path: Path, ws: Path, edits: list[dict[str, str]]) -> str:
    out: list[str] = []
    for rel_path in sorted({e["path"] for e in edits}):
        a = (repo_path / rel_path).read_text(encoding="utf-8").splitlines(keepends=True)
        b = (ws / rel_path).read_text(encoding="utf-8").splitlines(keepends=True)
        out.extend(difflib.unified_diff(a, b, f"a/{rel_path}", f"b/{rel_path}"))
    return "".join(out)


def finish(bus: EventBus, sb: Sandbox, budget: Budget, status: str, **kw: Any) -> dict[str, Any]:
    elapsed = round(time.time() - kw.get("started", time.time()), 2)
    report: dict[str, Any] = {
        "run_id": sb.run_id,
        "status": status,
        "elapsed_seconds": elapsed,
        "sandbox_backend": sb.backend,
        "provider": budget.provider,
        "model": budget.model,
        "tokens": {
            "input": budget.input,
            "output": budget.output,
            "total": budget.total,
            "estimated_cost_usd": budget.cost_usd,
        },
    }
    if kw.get("understanding"):
        report["understanding"] = kw["understanding"]
    if kw.get("location"):
        report["location"] = kw["location"]

    ctx: ToolContext | None = kw.get("ctx")
    if ctx and ctx.repro_test_path:
        report["repro_test_path"] = ctx.repro_test_path
        test_file = sb.workspace / ctx.repro_test_path
        if test_file.exists():
            report["repro_test"] = test_file.read_text(encoding="utf-8")
    if kw.get("locked_hash"):
        report["repro_test_hash"] = kw["locked_hash"]
    if kw.get("red"):
        report["red_output"] = kw["red"].output
    if status == "FIXED" and ctx is not None:
        report["diff"] = make_diff(kw["repo_path"], sb.workspace, ctx.edits)
        report["green_output"] = kw["green"].output
        report["suite"] = {
            "passed": kw["full"].passed,
            "failed": kw["full"].failed,
            "baseline_passed": kw["baseline"].passed,
            "new_failures": [],
        }
        if kw.get("fix_summary"):
            report["fix_summary"] = kw["fix_summary"]
    if kw.get("feedback"):
        report["why"] = kw["feedback"]

    report_path = sb.root / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bus.emit("run_finished", **report)
    return report
