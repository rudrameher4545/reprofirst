from pathlib import Path
import pytest

from backend.agent.orchestrator import run as run_pipeline
from backend.demo_replay import make_demo_phase_runner
from backend.events import EventBus


@pytest.mark.parametrize("demo_name", ["shopping_cart", "date_utils", "csv_parser"])
def test_full_pipeline_reproduces_locks_and_fixes_all_demo_repos(demo_name: str, tmp_path: Path):
    repo_path = (Path("demo_repos") / demo_name).resolve()
    issue_text = (repo_path / "ISSUE.md").read_text(encoding="utf-8")
    bus = EventBus()

    report = run_pipeline(
        issue_text=issue_text,
        repo_path=repo_path,
        bus=bus,
        sandbox_mode="local",
        runs_dir=tmp_path,
        phase_runner=make_demo_phase_runner(demo_name, step_delay=0.0),
    )

    assert report["status"] == "FIXED", report
    assert report["repro_test_path"].startswith("tests/test_reprofirst_")
    assert report["repro_test_hash"] and len(report["repro_test_hash"]) == 64
    assert report["diff"] and "--- a/" in report["diff"]
    assert report["suite"]["new_failures"] == []
    assert report["suite"]["passed"] > report["suite"]["baseline_passed"]
    assert (tmp_path / report["run_id"] / "report.json").exists()

    event_types = [ev["type"] for ev in bus.history]
    assert "run_started" in event_types
    assert "baseline" in event_types
    assert "test_locked" in event_types
    assert "run_finished" in event_types


def test_orchestrator_aborts_if_repro_test_tampered(tmp_path: Path):
    repo_path = Path("demo_repos/shopping_cart").resolve()
    issue_text = (repo_path / "ISSUE.md").read_text(encoding="utf-8")
    base_runner = make_demo_phase_runner("shopping_cart", step_delay=0.0)

    def tampering_runner(ctx, bus, budget, system, user_msg, submit_schema, max_turns=25):
        if ctx.phase == "FIX":
            # Simulate an adversary bypassing tool checks and mutating the locked test directly
            assert ctx.repro_test_path is not None
            (ctx.sandbox.workspace / ctx.repro_test_path).write_text("def test_hacked(): assert True\n")
            return {"summary": "tampered"}
        return base_runner(ctx, bus, budget, system, user_msg, submit_schema, max_turns)

    bus = EventBus()
    report = run_pipeline(
        issue_text=issue_text,
        repo_path=repo_path,
        bus=bus,
        sandbox_mode="local",
        runs_dir=tmp_path,
        phase_runner=tampering_runner,
    )
    assert report["status"] == "ABORTED_TEST_TAMPERED"
    assert "modified" in report["why"].lower()
