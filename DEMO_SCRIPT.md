# ReproFirst — 3-Minute Hackathon Demo Script

> **One-line pitch:** *"Don't trust the AI patch. Watch the test go red, then green."*

---

## Pre-Demo Checklist (5 Minutes Before Judges Arrive)

1. Start both servers with `make dev` (backend on `:8000`, frontend on `:5173`).
2. Open [http://localhost:5173](http://localhost:5173) in full-screen dark mode (110% browser zoom so judges in the back can read the RED/GREEN card).
3. Verify `Shopping Cart (Main Demo)` is pre-selected and its `ISSUE.md` is loaded.
4. Keep a second tab or terminal ready with `reprofirst check` output.
5. **Backup plan:** If hackathon Wi-Fi drops or API latency spikes, click **`Demo Replay (Real Pytest · No API Key Needed)`** — it executes the exact same state machine, real sandbox, real pytest, and real SHA-256 hash lock locally in ~8 seconds!

---

## Timed Walkthrough (3:00 Total)

### 0:00 – 0:20 · The Problem
> "Every AI coding tool today takes a bug report and hands you a patch. How do you know the bug is actually fixed — and that it didn't break something else or cheat on tests? You have to trust the AI."

### 0:20 – 0:35 · The Idea
> "We built **ReproFirst**. Instead of jumping to a fix, ReproFirst first turns the bug report into a minimal failing `pytest` test — **RED** — locks that test with a SHA-256 hash, fixes the root cause, and proves the test goes **GREEN** with zero regressions. Proof first, patch second."

### 0:35 – 2:00 · Live Run (`shopping_cart`)
1. Point to the left column:
   > "Here's a checkout bug: one ₹1000 item with a 10% coupon should cost ₹900, but customers are paying ₹810."
2. Click **Run ReproFirst**.
3. Narrate the center timeline as phases light up:
   - **Understand & Locate:** "Notice it parses expected vs actual into a structured spec, then greps only the files it needs — it never dumps the whole repo into context."
   - **Pause at RED card:**
     > "Stop and look at that big **RED** card. Here's the bug as executable code — `AssertionError: assert 810.0 == 900.0`. And notice the red **Test Locked** badge: a SHA-256 hash just locked this test and every existing test in the repo."
   - **Pause at GREEN card:**
     > "Now the agent patches `shopping_cart/cart.py` — a clean, minimal diff removing the duplicate subtotal discount — and the card flips to **GREEN**: **7 passed, 0 new failures** (5 baseline + 2 new repro tests)."
4. Click **Download Proof Report (.md)** briefly to show the artifact with diff, before/after pytest output, hash, time, and token cost.

### 2:00 – 2:30 · Why You Can Trust It (Guardrails)
> "A judge's first question is always: *what if the AI edits the test to make it pass?*
> It can't. We enforce 12 guardrails in Python code, not prompts:
> 1. `edit_source_file` blocks all test files during `FIX`.
> 2. Every test file is SHA-256 hash-locked before `FIX` and re-verified before `GREEN` — any tampering immediately aborts with `ABORTED_TEST_TAMPERED`.
> 3. `VERIFY_RED` runs both deterministic mechanical checks (rejecting import/syntax/fixture errors and `skip`/`xfail`) and a skeptical reviewer.
> 4. Tests run inside an isolated sandbox with network access disabled."

### 2:30 – 3:00 · Impact & Close
> "Even if ReproFirst can't fix a hard bug, it never hallucinates a fake pass — it stops honestly at `NOT_REPRODUCED` or `REPRODUCED_NOT_FIXED` and still hands you a verified failing test. And when it does fix the bug, your repo gains a permanent regression test forever.
>
> **Don't trust the AI patch — watch the test go red, then green.**"

---

## Judge Q&A Cheat Sheet

| Judge Question | Crisp Answer |
| --- | --- |
| **What if the AI writes a weak or trivial test?** | `VERIFY_RED` runs mechanical checks (no `skip`/`xfail`, no import/syntax errors, must genuinely fail) plus a separate skeptical Claude reviewer checking that the test asserts the exact expected behavior from the issue. |
| **What if the AI modifies the test during FIX?** | Two independent layers stop it: `edit_source_file` rejects any test path at the tool layer, and `check_test_tampering` re-hashes both the locked repro test and every pre-existing test file with SHA-256 before accepting GREEN. |
| **Could it hardcode a special-case fix for the test input?** | The `FIX` prompt forbids special-casing, the diff is shown prominently in the Proof Report, and the full regression suite runs. Next step: property-based fuzzing with Hypothesis during `VERIFY_GREEN`. |
| **Does it scale to large repos?** | Yes — the agent uses `list_files`, `grep`, and line-ranged `read_file` tools, so it never loads the entire repository into context. Currently focused on Python + `pytest`; the `Sandbox` runner interface is ready for JS/TS and Go. |
| **What happens if the bug can't be reproduced?** | After 4 attempts, the state machine cleanly exits with `NOT_REPRODUCED` and explains why — far better than applying an unverified patch. |
| **How is code execution kept safe?** | Runs execute in a disposable copy of the repo inside a Docker container with 1 GB RAM, 2 CPU cores, command timeouts, and bridge networking disconnected immediately after `pip install`. |
