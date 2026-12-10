import { CheckCircle2, Circle, Loader2, Lock, XCircle } from "lucide-react";
import { PHASES, type Phase } from "../useRun";

type Props = {
  current?: Phase;
  attempt?: number;
  done: Phase[];
  failedPhase?: Phase;
  lockedHash?: string;
};

const LABELS: Record<Phase, { name: string; hint: string }> = {
  UNDERSTAND: { name: "Understand", hint: "Extract expected vs actual spec" },
  LOCATE: { name: "Locate", hint: "Pinpoint buggy module & imports" },
  REPRODUCE: { name: "Reproduce", hint: "Write failing pytest case" },
  VERIFY_RED: { name: "Verify RED", hint: "Mechanical + skeptical review" },
  FIX: { name: "Fix", hint: "Minimal patch (tests locked)" },
  VERIFY_GREEN: { name: "Verify GREEN", hint: "Hash check + full regression suite" },
};

export function PhaseTimeline({
  current,
  attempt,
  done,
  failedPhase,
  lockedHash,
}: Props) {
  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-900/80 p-4">
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
          State Machine Phases
        </span>
        {lockedHash && (
          <span className="inline-flex items-center gap-1 rounded-full bg-red-950/70 border border-red-800/70 px-2.5 py-0.5 text-[11px] font-medium text-red-300">
            <Lock className="w-3 h-3" />
            Test Locked
          </span>
        )}
      </div>

      <ol className="space-y-2.5">
        {PHASES.map((phase) => {
          const isDone = done.includes(phase);
          const isFailed = failedPhase === phase && !isDone;
          const isRunning = current === phase && !isDone && !isFailed;
          const meta = LABELS[phase];

          return (
            <li
              key={phase}
              className={`flex items-center justify-between rounded-xl px-3 py-2 border transition ${
                isRunning
                  ? "border-sky-500/50 bg-sky-950/30"
                  : isDone
                  ? "border-emerald-900/50 bg-emerald-950/20"
                  : isFailed
                  ? "border-amber-700/60 bg-amber-950/30"
                  : "border-zinc-800/70 bg-zinc-950/40"
              }`}
            >
              <div className="flex items-center gap-3 min-w-0">
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                ) : isFailed ? (
                  <XCircle className="w-4 h-4 text-amber-400 shrink-0" />
                ) : isRunning ? (
                  <Loader2 className="w-4 h-4 text-sky-400 animate-spin shrink-0" />
                ) : (
                  <Circle className="w-4 h-4 text-zinc-700 shrink-0" />
                )}
                <div className="min-w-0">
                  <div
                    className={`text-sm font-medium ${
                      isRunning || isDone || isFailed ? "text-zinc-100" : "text-zinc-500"
                    }`}
                  >
                    {meta.name}
                  </div>
                  <div className="text-[11px] text-zinc-500 truncate">{meta.hint}</div>
                </div>
              </div>

              {isRunning && attempt && attempt > 0 && (
                <span className="text-[11px] font-mono text-sky-300 bg-sky-950 px-2 py-0.5 rounded-md border border-sky-800/60 shrink-0">
                  try #{attempt}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
