# ReproFirst

> **"Don't trust the AI patch. Watch the test go red, then green."**

ReproFirst is an AI debugging agent built for Python + `pytest` repositories that **proves a bug exists before touching production code**. Given a bug report, GitHub issue, or stack trace, ReproFirst first writes a minimal failing reproduction test (**RED**), verifies the failure both mechanically and semantically, **SHA-256 locks** the entire test suite so the AI cannot cheat, writes the smallest root-cause patch, and proves the locked test passes with **zero regressions** (**GREEN**).

---

The [initial implementation](https://github.com/rudrameher4545/reprofirst/commit/438a491) credits Claude Haiku 5.5 as co-author.

## Why ReproFirst?

Most AI coding tools hand you a diff and ask you to trust it. ReproFirst flips the workflow to **proof first, patch second**:

1. **Executable proof of the bug (RED)** — Every run starts by producing a concrete, minimal `pytest` file that fails on the unpatched codebase for the exact reason described in the bug report.
2. **Code-enforced guardrails (not just prompts)** — Once RED is verified, the reproduction test and every existing test file are **SHA-256 hash-locked**, and test edits are blocked at the tool layer. The AI literally cannot weaken or delete tests to fake a pass.
3. **Permanent regression protection (GREEN)** — Every verified fix comes with a clean unified diff, full regression suite verification (`N passed, 0 new failures`), and a downloadable Proof Report (`.md` / `.json`).

---

## Architecture & State Machine

ReproFirst is a **deterministic Python state machine** wrapping Claude tool-use loops. Claude executes tools inside each phase, while **Python code** controls every phase transition, guardrail check, hash lock, and retry loop.

```mermaid
flowchart TD
    A[SETUP: Sandbox + Baseline Suite] --> B[UNDERSTAND: Parse Bug Spec]
    B --> C[LOCATE: Grep & Inspect Source + Imports]
    C --> D[REPRODUCE: Write tests/test_reprofirst_*.py]
    D --> E{VERIFY_RED: Mechanical + Skeptical Reviewer}
    E -- Rejected (max 4 retries) --> D
    E -- Exhausted --> X1[NOT_REPRODUCED]
    E -- Valid RED --> F[LOCK: SHA-256 Hash Lock All Tests]
    F --> G[FIX: Minimal Source Edit Only]
    G --> H{VERIFY_GREEN: Hash Check + Repro + Full Suite}
    H -- Test Modified --> X2[ABORTED_TEST_TAMPERED]
    H -- Fail or Regression (max 5 retries) --> G
    H -- Exhausted --> X3[REPRODUCED_NOT_FIXED]
    H -- All Pass & 0 Regressions --> I[FIXED: Generate Proof Report]
```

### Data Flow

```text
Dashboard (React + Vite) / Typer CLI
        │
        ▼ POST /api/runs
FastAPI Backend (backend/app.py)
        │  spawns background worker thread
        ▼
Orchestrator State Machine (backend/agent/orchestrator.py)
   ├── Claude Tool-Use Loop (backend/agent/loop.py)
   ├── Phase-Scoped Tools (backend/agent/tools.py)
   ├── Code-Enforced Guardrails (backend/agent/guardrails.py)
   └── Isolated Sandbox Runner (backend/sandbox/docker_runner.py)
        │  emits live events
        ▼
EventBus (backend/events.py) ──► SSE Stream (/api/runs/{id}/events) ──► Live RED → GREEN UI
                             └──► runs/<run_id>/report.json & report.md
```

---

## Project Structure

```text
reprofirst/
├── backend/
│   ├── app.py                  # FastAPI + SSE streaming + Proof Report endpoints
│   ├── config.py               # Environment settings (.env via pydantic-settings)
│   ├── events.py               # Thread-safe pub/sub EventBus
│   ├── models.py               # Pydantic v2 API & report schemas
│   ├── demo_replay.py          # Deterministic offline demo runner (uses real pytest + guardrails)
│   ├── agent/
│   │   ├── orchestrator.py     # 8-phase state machine, retries, SHA-256 lock, diff builder
│   │   ├── loop.py             # Anthropic Claude tool-use loop + token/cost budget
│   │   ├── tools.py            # Sandboxed tools + JSON schemas + phase tool allowlists
│   │   ├── prompts.py          # Phase system prompts + structured submit schemas
│   │   └── guardrails.py       # SHA-256 tamper detection, mechanical RED check, regression diff
│   ├── sandbox/
│   │   └── docker_runner.py    # Docker container sandbox (network OFF) + local venv fallback
│   └── ingest/
│       └── github.py           # GitHub issue fetcher, repo cloner, optional PR creator
├── cli/
│   └── main.py                 # Typer + Rich terminal CLI (`reprofirst`)
├── frontend/                   # React 19 + Vite + TypeScript + Tailwind v4 + Framer Motion
│   └── src/
│       ├── App.tsx             # 3-column live RED → GREEN dashboard
│       ├── useRun.ts           # SSE event consumer hook + live timer
│       └── components/         # InputPanel, IssueSummary, PhaseTimeline, LiveLog,
│                               # StatusCard, CodePanel, DiffView, ProofReport
├── demo_repos/
│   ├── shopping_cart/          # Main demo: double coupon discount bug + ISSUE.md
│   ├── date_utils/             # Off-by-one cross-month bug + ISSUE.md
│   └── csv_parser/             # Stack trace issue: quoted commas bug + ISSUE.md
├── tests/                      # Automated unit & integration tests for ReproFirst
├── Dockerfile.sandbox          # Optional pre-baked python:3.11-slim + pytest image
├── Makefile                    # One-command setup, dev server, tests
├── pyproject.toml              # Package metadata & `reprofirst` CLI entry point
├── requirements.txt
├── .env.example
├── DEMO_SCRIPT.md              # 3-minute hackathon judge walkthrough & Q&A
└── README.md
```

---

## Quick Start (Setup in 3 Minutes)

### Prerequisites

- **Python 3.11+** (`python3 --version`)
- **Node.js 20+** (`node --version`)
- **An LLM API Key** — supports **Anthropic Claude**, **Google Gemini**, or **DeepSeek** (configure inside Dashboard **Settings** or in `.env`; optional if using Demo Replay mode)
- **Docker Desktop** (recommended for full container + network-off isolation; if unavailable, `SANDBOX_MODE=auto` automatically falls back to an isolated per-run local virtualenv so you can still run immediately)

### 1. Clone & Configure Environment

```bash
git clone https://github.com/rudrameher4545/reprofirst.git
cd reprofirst

cp .env.example .env
# Open .env and set ANTHROPIC_API_KEY, GEMINI_API_KEY, or DEEPSEEK_API_KEY
# (Or configure providers & keys directly inside Dashboard → Settings; skip for --demo-replay.)
```

`.env` is git-ignored, so your key never gets committed. Never put it in `.env.example`.

### 2. Install Backend, CLI & Frontend

Run every command below from the **project root** (the folder containing `Makefile`).

Using `Makefile` (recommended):

```bash
make setup
```

This creates `.venv/`, installs Python dependencies, installs the `reprofirst` command in editable mode, and runs `npm install` inside `frontend/`.

Or manually:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .

cd frontend && npm install && cd ..
```

> **Important:** activate the venv (`source .venv/bin/activate`) in every new terminal before running `reprofirst` or `uvicorn`. Or prefix commands with `.venv/bin/`, e.g. `.venv/bin/reprofirst check`.

### 3. (Optional) Pre-build Fast Docker Sandbox Image

Pre-installing `pytest` in a local image makes Docker runs start in ~1 second:

```bash
make docker-image
# Then set SANDBOX_IMAGE=reprofirst-sandbox:3.11 in .env
```

### 4. Check Environment Health

```bash
source .venv/bin/activate
reprofirst check
```

It reports whether the API key is set, which model is used, and whether Docker is available. "Anthropic API Key: NOT SET" is fine if you only plan to use `--demo-replay`.

### 5. Verify the Install

```bash
make test         # ReproFirst's own test suite (17 tests)
make test-demos   # Runs the tests inside each bundled demo repo
```

Both should finish green before you move on.

---

## How to Use (With Worked Examples)

### Option A — Live Web Dashboard (Best for Demos)

Start both the FastAPI backend (`:8000`) and React dashboard (`:5173`):

```bash
make dev
```

Or in two terminals:

```bash
# Terminal 1: Backend API + SSE
source .venv/bin/activate
uvicorn backend.app:app --reload --reload-dir backend --port 8000

# Terminal 2: React Dashboard
cd frontend && npm run dev
```

Open **[http://localhost:5173](http://localhost:5173)**:

1. Pick **`Shopping Cart (Main Demo) — Double coupon discount`** from the dropdown (its `ISSUE.md` auto-fills).
2. Click **`Run ReproFirst (Claude)`** to run the live Claude agent — or click **`Demo Replay (Real Pytest · No API Key Needed)`** to execute the real sandbox, real pytest, and real SHA-256 guardrails offline.
3. Watch the state machine advance:
   - `UNDERSTAND` → extracts Expected (`900.0`) vs Actual (`810.0`).
   - `LOCATE` → pinpoints `Cart.total()` in `shopping_cart/cart.py`.
   - `REPRODUCE` & `VERIFY_RED` → writes `tests/test_reprofirst_*.py`, runs `pytest`, and flips the hero card to **RED** with the failing assertion output.
   - **SHA-256 Lock engages** on the test file.
   - `FIX` & `VERIFY_GREEN` → applies a minimal patch, re-verifies all test hashes, runs the full test suite, and animates the hero card to **GREEN** (`7 passed, 0 new failures`).
4. Click **`Download Proof Report (.md)`** to export the complete audit trail.

---

### Option B — Command Line Interface (`reprofirst`)

#### Example 1: Main Demo (`shopping_cart` — Double Coupon Bug)

```bash
# Default provider (from .env or Dashboard Settings)
reprofirst run \
  --issue demo_repos/shopping_cart/ISSUE.md \
  --repo demo_repos/shopping_cart

# Or override provider & model per run (anthropic | gemini | deepseek)
reprofirst run --issue demo_repos/shopping_cart/ISSUE.md --repo demo_repos/shopping_cart --provider gemini --model gemini-2.5-flash
reprofirst run --issue demo_repos/shopping_cart/ISSUE.md --repo demo_repos/shopping_cart --provider deepseek --model deepseek-chat
```

Expected flow in terminal:
- Baseline: `5 passed, 0 failed`
- `VERIFY_RED`: **RED** (`AssertionError: assert 810.0 == 900.0`)
- `HASH LOCK ENGAGED`: locks `tests/test_reprofirst_*.py`
- `VERIFY_GREEN`: **GREEN** (`7 passed, 0 new failures`)
- Prints unified diff and saves `runs/<run_id>/report.json`.

#### Example 2: Stack Trace Input (`csv_parser` — Quoted Commas Bug)

```bash
reprofirst run \
  --issue demo_repos/csv_parser/ISSUE.md \
  --repo demo_repos/csv_parser
```

Even when `ISSUE.md` is a raw Python traceback (`ValueError: Row has 4 cells, expected 3`), ReproFirst extracts the failing line and CSV input, writes a failing test, and switches `parse_line()` to `csv.reader`.

#### Example 3: Cross-Month Off-by-One (`date_utils`)

```bash
reprofirst run \
  --issue demo_repos/date_utils/ISSUE.md \
  --repo demo_repos/date_utils
```

#### Example 4: Offline Demo Replay via CLI (No API Key Needed)

Runs the **real** orchestrator, **real** sandbox, **real** `pytest`, and **real** SHA-256 guardrails with scripted agent steps:

```bash
reprofirst run \
  --issue demo_repos/shopping_cart/ISSUE.md \
  --repo demo_repos/shopping_cart \
  --demo-replay
```

#### Example 5: Real GitHub Issue + Optional Pull Request

```bash
# Requires GITHUB_TOKEN in .env for --open-pr (only use on your own repos/forks!)
reprofirst run \
  --issue https://github.com/<owner>/<repo>/issues/<number> \
  --repo https://github.com/<owner>/<repo> \
  --open-pr
```

List all bundled demo repos and ready-to-run commands anytime:

```bash
reprofirst demos
```

---

### Option C — REST & SSE API Directly (`curl`)

```bash
# 1. Start a run
curl -s -X POST http://localhost:8000/api/runs \
  -H "Content-Type: application/json" \
  -d '{"repo": "shopping_cart", "issue_text": "Cart: one item 1000. Apply 10% coupon. Expected 900, actual 810."}'

# 2. Stream live Server-Sent Events
curl -N http://localhost:8000/api/runs/<run_id>/events

# 3. Fetch Proof Report (JSON or Markdown)
curl -s http://localhost:8000/api/runs/<run_id>/report
curl -s http://localhost:8000/api/runs/<run_id>/report.md
```

---

## The 12 Code-Enforced Guardrails

Prompts are suggestions; **code is law**. Every guardrail below is enforced deterministically in Python:

| # | Guardrail | Where Enforced |
| --- | --- | --- |
| 1 | **Baseline Snapshot** — Pre-existing failing tests recorded before any change | `backend/agent/orchestrator.py` |
| 2 | **Strict Repro Path** — Only `tests/test_reprofirst_*.py` can be written | `backend/agent/tools.py:write_test_file` |
| 3 | **No Skip / Xfail** — `pytest.skip`, `pytest.xfail`, `@pytest.mark.skip/xfail`, `@unittest.skip` blocked | `backend/agent/tools.py:write_test_file` |
| 4 | **Mechanical RED Validation** — Rejects pass, timeout (`124`), collection error, `ImportError`, `SyntaxError`, `NameError`, missing fixture | `backend/agent/guardrails.py:verify_red_mechanical` |
| 5 | **Skeptical Semantic Judge** — Dedicated `VERIFY_RED` reviewer confirms test asserts expected issue behavior | `backend/agent/orchestrator.py` + `prompts.py` |
| 6 | **SHA-256 Repro Hash Lock** — Reproduction test hash locked before `FIX` and verified in `VERIFY_GREEN` | `backend/agent/guardrails.py:file_hash` |
| 7 | **Full Test-Suite Tamper Detection** — Tool blocks test edits during `FIX` AND `all_tests_hash` verifies no existing test file changed (`ABORTED_TEST_TAMPERED`) | `tools.py:edit_source_file` + `guardrails.py:check_test_tampering` |
| 8 | **Zero New Regressions** — Diffs `after.failing_tests` against baseline | `backend/agent/guardrails.py:new_failures` |
| 9 | **Bounded Retry Loops** — Max 4 repro attempts, max 5 fix attempts | `backend/agent/orchestrator.py` |
| 10 | **Resource & Token Budgets** — `install_timeout`, `test_timeout`, `MAX_TOKENS_PER_RUN`, Docker CPU/RAM limits | `docker_runner.py` + `loop.py` |
| 11 | **Network Disabled During Tests** — Docker bridge network disconnected immediately after `install()` | `backend/sandbox/docker_runner.py` |
| 12 | **Safe GitHub Automation** — Never pushes to default branch; PRs only with explicit `--open-pr` flag; tokens sanitized from logs | `backend/ingest/github.py` |

---

## Bundled Demo Repositories

| Repo | Bug Category | Baseline Tests | Planted Bug |
| --- | --- | --- | --- |
| [`demo_repos/shopping_cart`](demo_repos/shopping_cart/ISSUE.md) | Logic / checkout | 5 passing | Applies coupon per item *and* again to the subtotal (1000 → 810 instead of 900) |
| [`demo_repos/date_utils`](demo_repos/date_utils/ISSUE.md) | Off-by-one | 5 passing | Omits `+1` inclusive day count when crossing month or year boundaries |
| [`demo_repos/csv_parser`](demo_repos/csv_parser/ISSUE.md) | Stack trace / parsing | 5 passing | Uses `line.split(",")`, crashing with `ValueError` on quoted commas |

Verify all demo repos and ReproFirst's own test suite:

```bash
make test-demos
make test
```

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `reprofirst: command not found` | Activate the venv: `source .venv/bin/activate`, or run `.venv/bin/reprofirst`. Re-run `pip install -e .` if you moved the folder. |
| `Python 3.11+ required` | Install a newer Python (e.g. `brew install python@3.12`) and recreate `.venv` with that interpreter. |
| `npm: command not found` | Install Node.js 20+ from [nodejs.org](https://nodejs.org) and run `make setup` again. |
| Live run fails with an API / 401 error | Check that `.env` contains a valid `ANTHROPIC_API_KEY` and that you are in the project root (the app reads `.env` from the current folder). |
| `SANDBOX_MODE=docker` fails | Start Docker Desktop, or set `SANDBOX_MODE=auto` / `local` in `.env`. |
| Port 8000 or 5173 already in use | Stop the other process, or pick another port, e.g. `uvicorn backend.app:app --port 8001`. |
| Dashboard loads but shows connection errors | The backend must be running on port 8000 (`make dev` starts both servers). |
| Stale or messy run output | `make clean` deletes the `runs/` folder. |

## Known Limitations (Honest Scope)

- **Python + `pytest` only (for now):** The sandbox runner interface is intentionally modular so Node/Jest or Go runners can be plugged in next, but v1 focuses exclusively on rock-solid Python + `pytest`.
- **ImportError / NameError bugs:** Because `verify_red_mechanical` rejects `ImportError` and `NameError` to prevent broken AI-authored tests from counting as RED, bugs whose legitimate symptom *is* an `ImportError` or `NameError` are currently rejected as invalid RED failures.
- **Property-based anti-overfitting:** Current guardrails enforce minimal changes via prompts + full regression suites; adding automated property-based fuzzing (e.g., Hypothesis) during `VERIFY_GREEN` is a planned next step to catch edge-case overfitting.

---

## Hackathon Presentation

See [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) for the timed 3-minute judge walkthrough and Q&A cheat sheet.
