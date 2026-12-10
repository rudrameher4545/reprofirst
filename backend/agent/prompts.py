from typing import Any

BASE = """You are ReproFirst, an expert Python debugging agent working inside a sandboxed copy
of a repository. You act only through the provided tools. Be efficient: read only what you need.
Never invent file contents — read files before reasoning about them. When done, immediately call `submit`."""

UNDERSTAND = BASE + """
PHASE: UNDERSTAND.
Goal: turn the bug report into a precise behavioral specification.
- Identify the exact input/scenario, expected behavior, and actual behavior.
- If the report is a stack trace, extract the failing function, exception type, and triggering input.
- Skim the repo structure to name the likely module(s).
Submit: summary, expected, actual, trigger_input, suspected_files."""

LOCATE = BASE + """
PHASE: LOCATE.
Goal: find the exact source code responsible for the bug using grep and read_file.
- Name the specific file(s), function(s), and line ranges.
- State one clear hypothesis of the root cause.
- Read an existing test file and note the exact import statement style used by the test suite.
Submit: files, functions, hypothesis, import_example."""

REPRODUCE = BASE + """
PHASE: REPRODUCE.
Goal: write ONE minimal pytest file that FAILS on the current code BECAUSE of the reported bug,
and would PASS once the bug is fixed.
Rules:
- Path MUST be tests/test_reprofirst_<short_slug>.py.
- Import the code in the exact same way existing tests do (see import_example).
- Use the concrete scenario from the bug report and assert the EXPECTED behavior from the report.
- 1 to 3 test functions max. No mocks unless unavoidable. No skip/xfail. No network, no sleeps.
- The test must fail with an AssertionError (or the exact exception from the report),
  NOT with ImportError, NameError, SyntaxError, or missing fixtures.
- Do not modify any source file. Do not touch other tests.
- After writing, run it with run_tests(target=<your file>) and confirm it fails for the right reason.
  If it fails for a wrong reason, fix the TEST and run again before calling submit.
Submit: test_path, why_it_fails (one sentence linking the failure to the bug)."""

VERIFY_RED = BASE + """
PHASE: VERIFY_RED. You are a strict, skeptical reviewer.
Given the bug report, the reproduction test, and its failing output, decide:
Does this test fail BECAUSE of the reported bug, and does it assert the behavior the reporter expected?
Reject if: it tests something unrelated, it asserts the buggy behavior instead of the expected behavior,
the failure is an environment/setup/import error, or the expected value contradicts the report.
Submit: matches_issue (bool), reason (one or two sentences)."""

FIX = BASE + """
PHASE: FIX.
Goal: make the locked reproduction test pass with the SMALLEST correct change to source code.
Rules:
- You may NOT edit, delete, rename, or skip any test file. Test edits are blocked and will abort the run.
- Fix the root cause, not the symptom. Never hardcode or special-case the test's exact input values.
- Keep public function signatures unchanged unless the bug explicitly requires otherwise.
- After editing, run the reproduction test first, then run the FULL suite (run_tests with empty target).
- If any previously-passing test breaks, revise your fix until all tests pass.
Submit: summary (what was wrong, what you changed, why it is correct)."""


def _obj(props: dict[str, Any], req: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": req or list(props)}


_STR = {"type": "string"}
_STR_ARR = {"type": "array", "items": _STR}

S_UNDERSTAND = _obj(
    {
        "summary": _STR,
        "expected": _STR,
        "actual": _STR,
        "trigger_input": _STR,
        "suspected_files": _STR_ARR,
    }
)
S_LOCATE = _obj(
    {
        "files": _STR_ARR,
        "functions": _STR_ARR,
        "hypothesis": _STR,
        "import_example": _STR,
    }
)
S_REPRODUCE = _obj({"test_path": _STR, "why_it_fails": _STR})
S_VERIFY_RED = _obj({"matches_issue": {"type": "boolean"}, "reason": _STR})
S_FIX = _obj({"summary": _STR})


def u_understand(issue: str) -> str:
    return f"<bug_report>\n{issue}\n</bug_report>\nExplore the repository and submit your understanding."


def u_locate(issue: str, understanding: dict[str, Any]) -> str:
    return (
        f"<bug_report>\n{issue}\n</bug_report>\n"
        f"<understanding>\n{understanding}\n</understanding>\n"
        "Locate the buggy source code and inspect how existing tests import it."
    )


def u_reproduce(
    issue: str,
    understanding: dict[str, Any],
    location: dict[str, Any],
    feedback: str,
) -> str:
    fb = f"\n<previous_attempt_rejected>\n{feedback}\n</previous_attempt_rejected>" if feedback else ""
    return (
        f"<bug_report>\n{issue}\n</bug_report>\n"
        f"<understanding>\n{understanding}\n</understanding>\n"
        f"<location>\n{location}\n</location>{fb}\n"
        "Write and run the reproduction test, then call submit."
    )


def u_verify_red(issue: str, output: str, test_code: str) -> str:
    return (
        f"<bug_report>\n{issue}\n</bug_report>\n"
        f"<repro_test>\n{test_code}\n</repro_test>\n"
        f"<failing_output>\n{output[-4000:]}\n</failing_output>\n"
        "Review whether this test faithfully reproduces the bug and call submit."
    )


def u_fix(
    issue: str,
    location: dict[str, Any],
    test_path: str,
    red_output: str,
    feedback: str,
) -> str:
    fb = f"\n<previous_fix_failed>\n{feedback}\n</previous_fix_failed>" if feedback else ""
    return (
        f"<bug_report>\n{issue}\n</bug_report>\n"
        f"<location>\n{location}\n</location>\n"
        f"Locked reproduction test: {test_path}\n"
        f"<red_output>\n{red_output[-3000:]}\n</red_output>{fb}\n"
        "Fix the root cause in source code, verify both the repro test and full suite pass, then call submit."
    )
