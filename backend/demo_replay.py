"""Deterministic scripted phase runner for offline demo playback.

Executes the REAL ReproFirst orchestrator, Sandbox, guardrails, SHA-256 hash lock,
and live pytest test runs against the demo repos — substituting only the Claude API
responses with scripted tool calls so the pipeline can be demonstrated without Wi-Fi
or an Anthropic API key.
"""

import time
from typing import Any

from backend.agent.loop import Budget
from backend.agent.tools import (
    ToolContext,
    edit_source_file,
    grep,
    list_files,
    read_file,
    run_tests,
    write_test_file,
)
from backend.events import EventBus


DEMO_SCRIPTS: dict[str, dict[str, Any]] = {
    "shopping_cart": {
        "understand": {
            "thought": "Bug report describes a checkout double-discount bug: ₹1000 item with 10% coupon yields 810 instead of 900.",
            "result": {
                "summary": "Coupon discount is applied twice during Cart.total() calculation.",
                "expected": "Cart with one ₹1000 non-sale item and 10% coupon returns total 900.0.",
                "actual": "Cart.total() returns 810.0 because the 10% coupon is applied twice (1000 * 0.9 * 0.9).",
                "trigger_input": "Cart with Item('Item', 1000.0) and apply_coupon(10)",
                "suspected_files": ["shopping_cart/cart.py"],
            },
        },
        "locate": {
            "grep_pattern": "coupon_pct",
            "read_file": "shopping_cart/cart.py",
            "test_file": "tests/test_cart.py",
            "thought": "Found the bug in shopping_cart/cart.py: Cart.total() applies coupon_pct per item inside the loop AND again to subtotal after the loop.",
            "result": {
                "files": ["shopping_cart/cart.py"],
                "functions": ["Cart.total (lines 22-32)"],
                "hypothesis": "Cart.total() multiplies each item by (1 - coupon_pct/100) and then multiplies subtotal by (1 - coupon_pct/100) a second time.",
                "import_example": "from shopping_cart.cart import Cart, Item",
            },
        },
        "reproduce": {
            "thought": "Writing minimal reproduction test tests/test_reprofirst_double_coupon.py asserting expected total 900.0 for a ₹1000 item with 10% coupon.",
            "test_path": "tests/test_reprofirst_double_coupon.py",
            "test_content": (
                "from shopping_cart.cart import Cart, Item\n\n\n"
                "def test_coupon_applied_once():\n"
                "    cart = Cart()\n"
                "    cart.add(Item('Headphones', 1000.0))\n"
                "    cart.apply_coupon(10)\n"
                "    assert cart.total() == 900.0\n\n\n"
                "def test_coupon_with_sale_item():\n"
                "    cart = Cart()\n"
                "    cart.add(Item('Mouse', 1000.0, on_sale=True))\n"
                "    cart.apply_coupon(10)\n"
                "    assert cart.total() == 810.0\n"
            ),
            "why_it_fails": "Cart.total() returns 810.0 instead of 900.0 because the 10% coupon is applied twice.",
        },
        "verify_red": {
            "thought": "Verified: AssertionError shows 810.0 == 900.0 on the exact reported scenario. Test faithfully reproduces the issue.",
            "result": {
                "matches_issue": True,
                "reason": "The test reproduces the exact ₹1000 + 10% coupon scenario and fails with AssertionError (810.0 != 900.0), matching the bug report.",
            },
        },
        "fix": {
            "thought": "Removing the duplicate coupon discount block after the item loop in shopping_cart/cart.py and verifying the full suite.",
            "path": "shopping_cart/cart.py",
            "old_str": (
                "        if self.coupon_pct:\n"
                "            # BUG: coupon is mistakenly applied a second time to the whole subtotal\n"
                "            subtotal *= 1 - self.coupon_pct / 100\n"
                "        return round(subtotal, 2)"
            ),
            "new_str": "        return round(subtotal, 2)",
            "summary": "Removed the duplicate subtotal coupon multiplication in Cart.total() so coupons are applied once per cart.",
        },
    },
    "date_utils": {
        "understand": {
            "thought": "Bug report shows days_between(date(2026, 1, 30), date(2026, 2, 2)) returns 3 instead of inclusive count 4.",
            "result": {
                "summary": "days_between is off by one when start and end fall in different months.",
                "expected": "days_between(date(2026, 1, 30), date(2026, 2, 2)) returns 4 (inclusive).",
                "actual": "days_between returns 3 across month boundaries.",
                "trigger_input": "days_between(date(2026, 1, 30), date(2026, 2, 2))",
                "suspected_files": ["date_utils/core.py"],
            },
        },
        "locate": {
            "grep_pattern": "def days_between",
            "read_file": "date_utils/core.py",
            "test_file": "tests/test_core.py",
            "thought": "In date_utils/core.py, days_between adds +1 only when start and end share the same month and year, omitting +1 otherwise.",
            "result": {
                "files": ["date_utils/core.py"],
                "functions": ["days_between (lines 4-11)"],
                "hypothesis": "days_between omits the +1 inclusive offset whenever start and end cross a month or year boundary.",
                "import_example": "from date_utils.core import days_between, is_weekend",
            },
        },
        "reproduce": {
            "thought": "Writing minimal reproduction test tests/test_reprofirst_cross_month.py covering cross-month and cross-year ranges.",
            "test_path": "tests/test_reprofirst_cross_month.py",
            "test_content": (
                "from datetime import date\n"
                "from date_utils.core import days_between\n\n\n"
                "def test_days_between_across_months():\n"
                "    assert days_between(date(2026, 1, 30), date(2026, 2, 2)) == 4\n\n\n"
                "def test_days_between_across_years():\n"
                "    assert days_between(date(2025, 12, 30), date(2026, 1, 2)) == 4\n"
            ),
            "why_it_fails": "days_between returns 3 instead of 4 when crossing from January to February.",
        },
        "verify_red": {
            "thought": "Verified: AssertionError 3 == 4 directly confirms the off-by-one cross-month bug.",
            "result": {
                "matches_issue": True,
                "reason": "Test executes days_between(date(2026, 1, 30), date(2026, 2, 2)) and fails with AssertionError (3 != 4), matching the issue.",
            },
        },
        "fix": {
            "thought": "Simplifying days_between in date_utils/core.py to consistently return (end - start).days + 1 for all valid ranges.",
            "path": "date_utils/core.py",
            "old_str": (
                "    if start.month == end.month and start.year == end.year:\n"
                "        return (end - start).days + 1\n"
                "    # BUG: forgot +1 when crossing month or year boundaries\n"
                "    return (end - start).days"
            ),
            "new_str": "    return (end - start).days + 1",
            "summary": "Always include the +1 inclusive offset in days_between regardless of month or year boundaries.",
        },
    },
    "csv_parser": {
        "understand": {
            "thought": "Stack trace shows ValueError('Row has 4 cells, expected 3') in csv_parser/parser.py when parsing quoted field with comma.",
            "result": {
                "summary": "parse_line splits naively on commas, breaking quoted fields containing commas.",
                "expected": "Row Rudra,\"Bhubaneswar, Odisha\",9999 parses into 3 cells with city='Bhubaneswar, Odisha'.",
                "actual": "parse raises ValueError: Row has 4 cells, expected 3.",
                "trigger_input": 'name,city,phone\\nRudra,"Bhubaneswar, Odisha",9999',
                "suspected_files": ["csv_parser/parser.py"],
            },
        },
        "locate": {
            "grep_pattern": "def parse_line",
            "read_file": "csv_parser/parser.py",
            "test_file": "tests/test_parser.py",
            "thought": "csv_parser/parser.py uses line.split(',') in parse_line instead of quote-aware CSV parsing.",
            "result": {
                "files": ["csv_parser/parser.py"],
                "functions": ["parse_line (lines 1-3)", "parse (lines 6-17)"],
                "hypothesis": "parse_line splits raw strings on ',' without respecting double-quoted fields.",
                "import_example": "from csv_parser.parser import parse, parse_line",
            },
        },
        "reproduce": {
            "thought": "Writing minimal reproduction test tests/test_reprofirst_quoted_comma.py using the exact contact CSV row from the stack trace.",
            "test_path": "tests/test_reprofirst_quoted_comma.py",
            "test_content": (
                "from csv_parser.parser import parse\n\n\n"
                "def test_parse_quoted_field_with_comma():\n"
                '    csv_text = \'name,city,phone\\nRudra,"Bhubaneswar, Odisha",9999\\n\'\n'
                "    rows = parse(csv_text)\n"
                "    assert rows == [\n"
                "        {\"name\": \"Rudra\", \"city\": \"Bhubaneswar, Odisha\", \"phone\": \"9999\"}\n"
                "    ]\n"
            ),
            "why_it_fails": "parse() raises ValueError: Row has 4 cells, expected 3 on the quoted city field.",
        },
        "verify_red": {
            "thought": "Verified: ValueError('Row has 4 cells, expected 3') matches the exact stack trace in the bug report.",
            "result": {
                "matches_issue": True,
                "reason": "The reproduction test triggers the exact ValueError on quoted commas reported in the traceback.",
            },
        },
        "fix": {
            "thought": "Updating parse_line in csv_parser/parser.py to use Python's standard csv.reader for RFC-compliant quoted field parsing.",
            "path": "csv_parser/parser.py",
            "old_str": (
                "def parse_line(line: str) -> list[str]:\n"
                "    # BUG: splits naively on commas and fails when commas appear inside double quotes\n"
                "    return [cell.strip() for cell in line.split(\",\")]"
            ),
            "new_str": (
                "import csv\n\n\n"
                "def parse_line(line: str) -> list[str]:\n"
                "    row = next(csv.reader([line], skipinitialspace=True), [])\n"
                "    return [cell.strip() for cell in row]"
            ),
            "summary": "Replaced naive string splitting in parse_line with csv.reader so commas inside quoted fields are preserved.",
        },
    },
}


def make_demo_phase_runner(demo_name: str, step_delay: float = 0.6):
    """Return a phase_runner compatible with orchestrator.run for a scripted demo repo."""
    if demo_name not in DEMO_SCRIPTS:
        raise ValueError(f"Unknown demo repo for replay: {demo_name}")
    script = DEMO_SCRIPTS[demo_name]

    def scripted_run_phase(
        ctx: ToolContext,
        bus: EventBus,
        budget: Budget,
        system: str,
        user_msg: str,
        submit_schema: dict[str, Any],
        max_turns: int = 25,
    ) -> dict[str, Any]:
        def pause() -> None:
            if step_delay > 0:
                time.sleep(step_delay)

        def call(tool_name: str, fn, **kwargs):
            safe_args = {k: (v[:200] if isinstance(v, str) else v) for k, v in kwargs.items()}
            bus.emit("tool_call", phase=ctx.phase, tool=tool_name, args=safe_args)
            out = fn(ctx, **kwargs)
            if tool_name == "run_tests":
                bus.emit("test_result", phase=ctx.phase, raw=out)
            if tool_name == "write_test_file":
                bus.emit("file_written", path=kwargs["path"], content=kwargs["content"])
            pause()
            return out

        phase = ctx.phase
        if phase == "UNDERSTAND":
            budget.input += 1850
            budget.output += 320
            call("list_files", list_files, path=".", depth=3)
            bus.emit("agent_thought", phase=phase, text=script["understand"]["thought"])
            pause()
            return script["understand"]["result"]

        if phase == "LOCATE":
            budget.input += 2400
            budget.output += 410
            loc = script["locate"]
            call("grep", grep, pattern=loc["grep_pattern"])
            call("read_file", read_file, path=loc["read_file"], start_line=1, end_line=120)
            call("read_file", read_file, path=loc["test_file"], start_line=1, end_line=120)
            bus.emit("agent_thought", phase=phase, text=loc["thought"])
            pause()
            return loc["result"]

        if phase == "REPRODUCE":
            budget.input += 3100
            budget.output += 540
            rep = script["reproduce"]
            bus.emit("agent_thought", phase=phase, text=rep["thought"])
            pause()
            call("write_test_file", write_test_file, path=rep["test_path"], content=rep["test_content"])
            call("run_tests", run_tests, target=rep["test_path"])
            return {"test_path": rep["test_path"], "why_it_fails": rep["why_it_fails"]}

        if phase == "VERIFY_RED":
            budget.input += 2100
            budget.output += 210
            bus.emit("agent_thought", phase=phase, text=script["verify_red"]["thought"])
            pause()
            return script["verify_red"]["result"]

        if phase == "FIX":
            budget.input += 3400
            budget.output += 480
            fx = script["fix"]
            bus.emit("agent_thought", phase=phase, text=fx["thought"])
            pause()
            call("read_file", read_file, path=fx["path"], start_line=1, end_line=120)
            call(
                "edit_source_file",
                edit_source_file,
                path=fx["path"],
                old_str=fx["old_str"],
                new_str=fx["new_str"],
            )
            call("run_tests", run_tests, target=ctx.repro_test_path or "")
            call("run_tests", run_tests, target="")
            return {"summary": fx["summary"]}

        raise RuntimeError(f"Unsupported phase in demo replay: {phase}")

    return scripted_run_phase
