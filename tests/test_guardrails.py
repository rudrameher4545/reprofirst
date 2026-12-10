from pathlib import Path
from backend.agent.guardrails import (
    all_tests_hash,
    check_test_tampering,
    file_hash,
    new_failures,
    verify_red_mechanical,
)
from backend.sandbox.docker_runner import TestResult


def test_verify_red_accepts_genuine_assertion_failure():
    r = TestResult(
        exit_code=1,
        passed=0,
        failed=1,
        failing_tests=["tests.test_reprofirst_bug::test_coupon"],
        output="AssertionError: assert 810.0 == 900.0",
    )
    ok, why = verify_red_mechanical(r)
    assert ok is True
    assert "passed" in why.lower()


def test_verify_red_rejects_passing_test():
    r = TestResult(exit_code=0, passed=1, failed=0, output="1 passed")
    ok, _ = verify_red_mechanical(r)
    assert ok is False


def test_verify_red_rejects_wrong_reasons():
    for output in [
        "ModuleNotFoundError: No module named 'foo'",
        "ImportError: cannot import name 'bar'",
        "SyntaxError: invalid syntax",
        "NameError: name 'x' is not defined",
        "fixture 'db' not found",
        "no tests ran in 0.01s",
    ]:
        r = TestResult(exit_code=1, failed=1, output=output)
        ok, _ = verify_red_mechanical(r)
        assert ok is False, f"Expected rejection for: {output}"


def test_verify_red_rejects_timeout_and_collection_error():
    assert verify_red_mechanical(TestResult(exit_code=124, failed=1, output="timeout"))[0] is False
    assert verify_red_mechanical(TestResult(exit_code=2, collection_error=True, output="ERROR collecting"))[0] is False


def test_tamper_detection_catches_repro_and_existing_test_edits(tmp_path: Path):
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    existing = tests_dir / "test_existing.py"
    existing.write_text("def test_ok(): assert True\n")
    baseline_hashes = all_tests_hash(tmp_path)

    repro = tests_dir / "test_reprofirst_bug.py"
    repro.write_text("def test_bug(): assert 1 == 2\n")
    locked = file_hash(repro)

    # Intact
    tampered, _ = check_test_tampering(tmp_path, baseline_hashes, "tests/test_reprofirst_bug.py", locked)
    assert tampered is False

    # Mutate locked repro test
    repro.write_text("def test_bug(): assert 1 == 1\n")
    tampered, reason = check_test_tampering(tmp_path, baseline_hashes, "tests/test_reprofirst_bug.py", locked)
    assert tampered is True
    assert "modified" in reason.lower()

    # Restore repro test, mutate existing test
    repro.write_text("def test_bug(): assert 1 == 2\n")
    existing.write_text("def test_ok(): assert 1 == 1 # edited\n")
    tampered, reason = check_test_tampering(tmp_path, baseline_hashes, "tests/test_reprofirst_bug.py", locked)
    assert tampered is True
    assert "test_existing.py" in reason


def test_new_failures_excludes_baseline_and_repro():
    baseline = TestResult(exit_code=1, failing_tests=["tests.test_old::test_known_flake"])
    after = TestResult(
        exit_code=1,
        failing_tests=[
            "tests.test_old::test_known_flake",
            "tests.test_reprofirst_x::test_x",
            "tests.test_core::test_regression",
        ],
    )
    assert new_failures(baseline, after) == ["tests.test_core::test_regression"]
