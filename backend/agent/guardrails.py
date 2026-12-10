import hashlib
import re
from pathlib import Path

from backend.agent.tools import is_test_file
from backend.sandbox.docker_runner import TestResult

WRONG_REASONS: list[tuple[str, str]] = [
    (r"ModuleNotFoundError|ImportError", "Test failed due to an import error rather than the reported bug"),
    (r"SyntaxError|IndentationError", "Test contains a Python syntax or indentation error"),
    (r"NameError", "Test references an undefined identifier (NameError)"),
    (r"fixture '.*' not found", "Test references a missing pytest fixture"),
    (r"no tests ran", "Pytest collected zero tests"),
]


def file_hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def all_tests_hash(ws: Path) -> dict[str, str]:
    """Compute SHA-256 hashes of every test file in the workspace."""
    hashes: dict[str, str] = {}
    for p in sorted(ws.rglob("*.py")):
        rel = str(p.relative_to(ws)).replace("\\", "/")
        if any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(ws).parts):
            continue
        if is_test_file(rel):
            hashes[rel] = file_hash(p)
    return hashes


def check_test_tampering(
    ws: Path,
    baseline_test_hashes: dict[str, str],
    repro_test_path: str,
    locked_repro_hash: str,
) -> tuple[bool, str]:
    """Verify neither the locked repro test nor any pre-existing test file was modified, deleted, or added."""
    repro_file = ws / repro_test_path
    if not repro_file.exists():
        return True, f"Locked reproduction test was deleted: {repro_test_path}"
    if file_hash(repro_file) != locked_repro_hash:
        return True, f"Locked reproduction test was modified during FIX: {repro_test_path}"

    current_hashes = all_tests_hash(ws)
    expected_hashes = {**baseline_test_hashes, repro_test_path: locked_repro_hash}
    if current_hashes != expected_hashes:
        changed = sorted(
            k for k in set(current_hashes) | set(expected_hashes)
            if current_hashes.get(k) != expected_hashes.get(k)
        )
        return True, f"Test suite files tampered during FIX: {', '.join(changed)}"
    return False, "All test hashes intact"


def verify_red_mechanical(r: TestResult) -> tuple[bool, str]:
    """Deterministic checks ensuring the reproduction test genuinely failed for a valid reason."""
    if r.exit_code == 0:
        return False, "Test PASSED on unpatched code — bug was not reproduced"
    if r.exit_code == 124:
        return False, "Test timed out before completing"
    if r.collection_error:
        return False, "Pytest collection error — test did not execute"
    if r.failed + r.errors == 0:
        return False, "No failing test cases were recorded"
    for pat, why in WRONG_REASONS:
        if re.search(pat, r.output):
            return False, why
    return True, "Mechanical RED checks passed"


def new_failures(baseline: TestResult, after: TestResult) -> list[str]:
    """Return any previously passing tests that now fail (excluding the repro test itself)."""
    return sorted(
        set(after.failing_tests)
        - set(baseline.failing_tests)
        - {t for t in after.failing_tests if "test_reprofirst" in t}
    )
