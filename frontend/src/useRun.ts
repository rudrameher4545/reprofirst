import { useCallback, useEffect, useRef, useState } from "react";

export const PHASES = [
  "UNDERSTAND",
  "LOCATE",
  "REPRODUCE",
  "VERIFY_RED",
  "FIX",
  "VERIFY_GREEN",
] as const;

export type Phase = (typeof PHASES)[number];
export type Status = "idle" | "running" | "red" | "green" | "failed";

export type LogEntry = {
  id: number;
  kind: "thought" | "tool" | "system" | "red" | "green" | "lock" | "warn";
  phase?: string;
  text: string;
};

export type UnderstandSummary = {
  summary?: string;
  expected?: string;
  actual?: string;
  trigger_input?: string;
  suspected_files?: string[];
};

export type FinalReport = {
  run_id: string;
  status: string;
  elapsed_seconds?: number;
  sandbox_backend?: string;
  tokens?: {
    input: number;
    output: number;
    total: number;
    estimated_cost_usd: number;
  };
  repro_test_path?: string;
  repro_test?: string;
  repro_test_hash?: string;
  red_output?: string;
  green_output?: string;
  diff?: string;
  fix_summary?: string;
  suite?: {
    passed: number;
    failed: number;
    baseline_passed: number;
    new_failures: string[];
  };
  why?: string;
};

export type RunState = {
  runId?: string;
  sandboxBackend?: string;
  status: Status;
  isActive: boolean;
  isDemoReplay: boolean;
  current?: Phase;
  attempt?: number;
  done: Phase[];
  failedPhase?: Phase;
  log: LogEntry[];
  summary?: UnderstandSummary;
  baselinePassed?: number;
  testPath?: string;
  testCode?: string;
  lockedHash?: string;
  redOutput?: string;
  redReason?: string;
  greenSummary?: {
    passed: number;
    baselinePassed?: number;
    newFailures: string[];
  };
  diff?: string;
  final?: FinalReport;
  error?: string;
  elapsedSec: number;
};

const initial: RunState = {
  status: "idle",
  isActive: false,
  isDemoReplay: false,
  done: [],
  log: [],
  elapsedSec: 0,
};

function isTrackedPhase(value: string): value is Phase {
  return (PHASES as readonly string[]).includes(value);
}

export function useRun() {
  const [state, setState] = useState<RunState>(initial);
  const esRef = useRef<EventSource | null>(null);
  const startedAtRef = useRef<number | null>(null);
  const logSeqRef = useRef<number>(1);

  useEffect(() => {
    if (!state.isActive) return;
    const id = window.setInterval(() => {
      if (startedAtRef.current !== null) {
        setState((prev) => ({
          ...prev,
          elapsedSec: Math.max(0, (Date.now() - startedAtRef.current!) / 1000),
        }));
      }
    }, 100);
    return () => window.clearInterval(id);
  }, [state.isActive]);

  useEffect(() => {
    return () => {
      esRef.current?.close();
    };
  }, []);

  const nextLog = (
    kind: LogEntry["kind"],
    text: string,
    phase?: string
  ): LogEntry => ({
    id: logSeqRef.current++,
    kind,
    phase,
    text,
  });

  const attachStream = useCallback((runId: string, isDemoReplay: boolean) => {
    esRef.current?.close();
    const src = new EventSource(`/api/runs/${runId}/events`);
    esRef.current = src;

    const on = (type: string, fn: (data: any) => void) => {
      src.addEventListener(type, (msg) => {
        try {
          fn(JSON.parse((msg as MessageEvent).data));
        } catch {
          // ignore malformed payload
        }
      });
    };

    on("run_started", (e) => {
      setState((p) => ({
        ...p,
        runId: e.run_id ?? runId,
        sandboxBackend: e.sandbox_backend,
        log: [
          ...p.log,
          nextLog(
            "system",
            `Run ${e.run_id ?? runId} started (${isDemoReplay ? "demo replay · real pytest" : "live Claude agent"} · sandbox: ${e.sandbox_backend ?? "auto"})`
          ),
        ],
      }));
    });

    on("baseline", (e) => {
      setState((p) => ({
        ...p,
        baselinePassed: e.passed,
        log: [
          ...p.log,
          nextLog(
            "system",
            `Baseline suite verified: ${e.passed} passed, ${e.failed ?? 0} failed`
          ),
        ],
      }));
    });

    on("phase_started", (e) => {
      const phaseName: string = e.phase;
      setState((p) => {
        if (!isTrackedPhase(phaseName)) {
          return {
            ...p,
            runId,
            log: [...p.log, nextLog("system", `Starting ${phaseName}...`, phaseName)],
          };
        }
        return {
          ...p,
          runId,
          current: phaseName,
          attempt: e.attempt,
          log: [
            ...p.log,
            nextLog(
              "system",
              `Phase ${phaseName.replace("_", " ")}${e.attempt ? ` (attempt ${e.attempt})` : ""}`,
              phaseName
            ),
          ],
        };
      });
    });

    on("phase_done", (e) => {
      const phaseName: string = e.phase;
      setState((p) => ({
        ...p,
        done: isTrackedPhase(phaseName)
          ? Array.from(new Set([...p.done, phaseName]))
          : p.done,
        summary: phaseName === "UNDERSTAND" ? e.result : p.summary,
      }));
    });

    on("agent_thought", (e) => {
      setState((p) => ({
        ...p,
        log: [...p.log, nextLog("thought", e.text, e.phase)],
      }));
    });

    on("tool_call", (e) => {
      const argsStr = JSON.stringify(e.args ?? {}).slice(0, 110);
      setState((p) => ({
        ...p,
        log: [...p.log, nextLog("tool", `${e.tool} ${argsStr}`, e.phase)],
      }));
    });

    on("file_written", (e) => {
      setState((p) => ({
        ...p,
        testPath: e.path,
        testCode: e.content,
        log: [...p.log, nextLog("system", `Wrote reproduction test: ${e.path}`, "REPRODUCE")],
      }));
    });

    on("test_locked", (e) => {
      setState((p) => ({
        ...p,
        testPath: e.path ?? p.testPath,
        lockedHash: e.sha256,
        log: [
          ...p.log,
          nextLog(
            "lock",
            `SHA-256 hash locked ${e.path} (${String(e.sha256 ?? "").slice(0, 12)}…)`,
            "VERIFY_RED"
          ),
        ],
      }));
    });

    on("test_result", (e) => {
      if (e.status === "red" && e.phase === "VERIFY_RED") {
        setState((p) => ({
          ...p,
          status: "red",
          redOutput: e.output,
          redReason: e.reason,
          log: [
            ...p.log,
            nextLog("red", `RED CONFIRMED — ${e.reason || "Reproduction test fails as reported"}`, "VERIFY_RED"),
          ],
        }));
      } else if (e.status === "invalid") {
        setState((p) => ({
          ...p,
          log: [
            ...p.log,
            nextLog("warn", `Rejected: ${e.reason || "Invalid test failure"}`, e.phase),
          ],
        }));
      } else if (e.status === "green") {
        setState((p) => ({
          ...p,
          status: "green",
          greenSummary: {
            passed: e.passed ?? 0,
            baselinePassed: e.baseline_passed ?? p.baselinePassed,
            newFailures: e.new_failures ?? [],
          },
          log: [
            ...p.log,
            nextLog(
              "green",
              `GREEN CONFIRMED — ${e.passed ?? 0} passed, ${(e.new_failures ?? []).length} new failures`,
              "VERIFY_GREEN"
            ),
          ],
        }));
      }
    });

    on("run_finished", (e: FinalReport) => {
      src.close();
      const elapsed =
        typeof e.elapsed_seconds === "number"
          ? e.elapsed_seconds
          : startedAtRef.current
          ? (Date.now() - startedAtRef.current) / 1000
          : 0;
      setState((p) => {
        const finalStatus: Status =
          e.status === "FIXED"
            ? "green"
            : e.status === "REPRODUCED_NOT_FIXED"
            ? "red"
            : "failed";
        return {
          ...p,
          isActive: false,
          status: finalStatus,
          final: e,
          diff: e.diff ?? p.diff,
          testCode: e.repro_test ?? p.testCode,
          testPath: e.repro_test_path ?? p.testPath,
          lockedHash: e.repro_test_hash ?? p.lockedHash,
          redOutput: e.red_output ?? p.redOutput,
          greenSummary: e.suite
            ? {
                passed: e.suite.passed,
                baselinePassed: e.suite.baseline_passed,
                newFailures: e.suite.new_failures ?? [],
              }
            : p.greenSummary,
          done: e.status === "FIXED" ? [...PHASES] : p.done,
          failedPhase: e.status !== "FIXED" ? p.current : undefined,
          error: e.status === "ERROR" ? e.why : undefined,
          elapsedSec: elapsed,
          log: [
            ...p.log,
            nextLog(
              e.status === "FIXED" ? "green" : "warn",
              `Run finished with status: ${e.status}${e.why ? ` — ${e.why}` : ""}`
            ),
          ],
        };
      });
    });

    src.onerror = () => {
      // EventSource automatically closes when run_finished arrives; ignore post-finish closes.
      setState((p) => {
        if (!p.isActive) return p;
        src.close();
        return {
          ...p,
          isActive: false,
          status: "failed",
          error: "Lost SSE connection to backend. Check that uvicorn is running on port 8000.",
        };
      });
    };
  }, []);

  const start = useCallback(
    async (opts: {
      repo: string;
      issueText?: string;
      issueUrl?: string;
      provider?: string;
      model?: string;
    }) => {
      esRef.current?.close();
      startedAtRef.current = Date.now();
      logSeqRef.current = 1;
      setState({
        ...initial,
        status: "running",
        isActive: true,
        isDemoReplay: false,
      });

      try {
        const res = await fetch("/api/runs", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            repo: opts.repo,
            issue_text: opts.issueText || null,
            issue_url: opts.issueUrl || null,
            provider: opts.provider || null,
            model: opts.model || null,
          }),
        });
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({ detail: res.statusText }));
          throw new Error(errBody.detail || `HTTP ${res.status}`);
        }
        const { run_id } = await res.json();
        attachStream(run_id, false);
      } catch (err: any) {
        setState((p) => ({
          ...p,
          isActive: false,
          status: "failed",
          error: err?.message || "Failed to start run",
        }));
      }
    },
    [attachStream]
  );

  const startDemoReplay = useCallback(
    async (repo: string) => {
      esRef.current?.close();
      startedAtRef.current = Date.now();
      logSeqRef.current = 1;
      setState({
        ...initial,
        status: "running",
        isActive: true,
        isDemoReplay: true,
      });

      try {
        const res = await fetch("/api/runs/demo-replay", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ repo }),
        });
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({ detail: res.statusText }));
          throw new Error(errBody.detail || `HTTP ${res.status}`);
        }
        const { run_id } = await res.json();
        attachStream(run_id, true);
      } catch (err: any) {
        setState((p) => ({
          ...p,
          isActive: false,
          status: "failed",
          error: err?.message || "Failed to start demo replay",
        }));
      }
    },
    [attachStream]
  );

  return { state, start, startDemoReplay };
}
