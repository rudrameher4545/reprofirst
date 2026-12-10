import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.sandbox.docker_runner import Sandbox


@dataclass
class ToolContext:
    sandbox: Sandbox
    phase: str
    repro_test_path: str | None = None
    submitted: dict[str, Any] | None = None
    edits: list[dict[str, str]] = field(default_factory=list)


class ToolError(Exception):
    """Raised when a tool call violates phase, path, or guardrail constraints."""


def _safe(ctx: ToolContext, rel: str) -> Path:
    ws = ctx.sandbox.workspace.resolve()
    p = (ws / rel).resolve()
    if not p.is_relative_to(ws):
        raise ToolError(f"Path escapes sandbox workspace: {rel}")
    return p


def is_test_file(rel: str) -> bool:
    normalized = rel.replace("\\", "/").lstrip("./")
    name = Path(normalized).name
    return (
        normalized.startswith("tests/")
        or "/tests/" in normalized
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name == "conftest.py"
    )


def list_files(ctx: ToolContext, path: str = ".", depth: int = 3) -> str:
    base = _safe(ctx, path)
    if not base.exists():
        raise ToolError(f"Path not found: {path}")
    base_parts = len(base.relative_to(ctx.sandbox.workspace).parts) if base != ctx.sandbox.workspace else 0
    out: list[str] = []
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(ctx.sandbox.workspace)
        if len(rel.parts) - base_parts > depth:
            continue
        if any(part.startswith(".") or part == "__pycache__" or part.endswith(".egg-info") for part in rel.parts):
            continue
        out.append(str(rel) + ("/" if p.is_dir() else ""))
    return "\n".join(out[:300]) or "(empty)"


def read_file(ctx: ToolContext, path: str, start_line: int = 1, end_line: int = 200) -> str:
    p = _safe(ctx, path)
    if not p.is_file():
        raise ToolError(f"File not found: {path}")
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    end = min(len(lines), max(start, end_line))
    chunk = lines[start - 1 : end]
    body = "\n".join(f"{i}: {line}" for i, line in enumerate(chunk, start))
    return f"{body}\n[{len(lines)} lines total]"


def grep(ctx: ToolContext, pattern: str, path: str = ".") -> str:
    target = _safe(ctx, path)
    if not target.exists():
        raise ToolError(f"Path not found: {path}")
    res = subprocess.run(
        ["grep", "-rnE", "--include=*.py", "--", pattern, str(target)],
        capture_output=True,
        text=True,
        timeout=20,
    )
    ws = str(ctx.sandbox.workspace.resolve()) + "/"
    cleaned = res.stdout.replace(ws, "")
    return cleaned[:6000] or "No matches"


def write_test_file(ctx: ToolContext, path: str, content: str) -> str:
    if ctx.phase != "REPRODUCE":
        raise ToolError("write_test_file is only allowed in the REPRODUCE phase")
    normalized = path.replace("\\", "/").lstrip("./")
    if not normalized.startswith("tests/") or not Path(normalized).name.startswith("test_reprofirst") or not normalized.endswith(".py"):
        raise ToolError("Path must match tests/test_reprofirst_<slug>.py")
    if re.search(r"pytest\.(skip|xfail)|@pytest\.mark\.(skip|xfail)|@unittest\.skip", content):
        raise ToolError("skip/xfail decorators or calls are not allowed in reproduction tests")
    p = _safe(ctx, normalized)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    ctx.repro_test_path = normalized
    return f"Wrote {normalized} ({len(content.splitlines())} lines)"


def edit_source_file(ctx: ToolContext, path: str, old_str: str, new_str: str) -> str:
    if ctx.phase != "FIX":
        raise ToolError("edit_source_file is only allowed in the FIX phase")
    normalized = path.replace("\\", "/").lstrip("./")
    if is_test_file(normalized):
        raise ToolError("Editing test files is strictly forbidden during FIX")
    p = _safe(ctx, normalized)
    if not p.is_file():
        raise ToolError(f"Source file not found: {normalized}")
    text = p.read_text(encoding="utf-8")
    count = text.count(old_str)
    if count != 1:
        raise ToolError(f"old_str matched {count} times; must match exactly 1 time")
    p.write_text(text.replace(old_str, new_str, 1), encoding="utf-8")
    ctx.edits.append({"path": normalized, "old": old_str, "new": new_str})
    return f"Edited {normalized}"


def run_tests(ctx: ToolContext, target: str = "") -> str:
    if target and not re.fullmatch(r"[\w/.\-:\[\]]+", target):
        raise ToolError(f"Invalid pytest target: {target}")
    r = ctx.sandbox.run_tests(target)
    return json.dumps(
        {
            "exit_code": r.exit_code,
            "passed": r.passed,
            "failed": r.failed,
            "errors": r.errors,
            "collection_error": r.collection_error,
            "failing_tests": r.failing_tests,
            "output": r.output,
        }
    )


def submit(ctx: ToolContext, **kwargs: Any) -> str:
    ctx.submitted = kwargs
    return "Submitted"


TOOL_FUNCS = {
    fn.__name__: fn
    for fn in [
        list_files,
        read_file,
        grep,
        write_test_file,
        edit_source_file,
        run_tests,
        submit,
    ]
}

SCHEMAS: dict[str, dict[str, Any]] = {
    "list_files": {
        "description": "List repository files as a relative tree.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative directory path (default '.')"},
                "depth": {"type": "integer", "description": "Max folder depth (default 3)"},
            },
        },
    },
    "read_file": {
        "description": "Read a line range of a file in the repository, prefixed with 1-based line numbers.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "start_line": {"type": "integer"},
                "end_line": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
    "grep": {
        "description": "Extended regex search across .py files in the repository.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
                "path": {"type": "string"},
            },
            "required": ["pattern"],
        },
    },
    "write_test_file": {
        "description": "Create or overwrite the reproduction test at tests/test_reprofirst_<slug>.py.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["path", "content"],
        },
    },
    "edit_source_file": {
        "description": "Replace one exact, unique snippet in a non-test source file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_str": {"type": "string"},
                "new_str": {"type": "string"},
            },
            "required": ["path", "old_str", "new_str"],
        },
    },
    "run_tests": {
        "description": "Run pytest inside the sandbox. Pass a target path like tests/test_x.py or leave empty to run the entire suite.",
        "input_schema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
            },
        },
    },
}

PHASE_TOOLS: dict[str, list[str]] = {
    "UNDERSTAND": ["list_files", "read_file", "grep"],
    "LOCATE": ["list_files", "read_file", "grep"],
    "REPRODUCE": ["list_files", "read_file", "grep", "write_test_file", "run_tests"],
    "VERIFY_RED": ["read_file", "run_tests"],
    "FIX": ["read_file", "grep", "edit_source_file", "run_tests"],
}
