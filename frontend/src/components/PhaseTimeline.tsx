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
  UNDERSTAND: { name: "Understand", hint: "Expected vs actual" },
  LOCATE: { name: "Locate", hint: "Pinpoint source" },
  REPRODUCE: { name: "Reproduce", hint: "Write failing test" },
  VERIFY_RED: { name: "Verify RED", hint: "Mechanical + judge" },
  FIX: { name: "Fix", hint: "Minimal patch" },
  VERIFY_GREEN: { name: "Verify GREEN", hint: "Hash + regression" },
};

export function PhaseTimeline({
  current,
  attempt,
  done,
  failedPhase,
  lockedHash,
}: Props) {
  const pct = Math.round((done.length / PHASES.length) * 100);
  const barColor = failedPhase
    ? "bg-amber-400"
    : pct === 100
    ? "bg-emerald-400"
    : lockedHash
    ? "bg-rose-400"
    : "bg-sky-400";

  return (
    <div className="studio-panel rounded-2xl p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-zinc-100">State Machine Pipeline</span>
        <div className="flex items-center gap-2">
          {lockedHash && (
            <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 border border-rose-500/35 px-2.5 py-0.5 text-[11px] font-medium text-rose-200">
              <Lock className="w-3 h-3" />
              Test Locked
            </span>
          )}
          <span className="text-[11px] font-mono tabular-nums text-zinc-400">
            {done.length}/{PHASES.length}
          </span>
        </div>
      </div>

      {/* Live progress bar */}
      <div className="h-1.5 w-full rounded-full bg-[#0b0c11] overflow-hidden border border-white/[0.05]">
        <div
          className={`h-full rounded-full transition-all duration-500 ease-out ${barColor}`}
          style={{ width: `${Math.max(pct, current ? 8 : 0)}%` }}
        />
      </div>

      <ol className="grid grid-cols-2 gap-2">
        {PHASES.map((phase) => {
          const isDone = done.includes(phase);
          const isFailed = failedPhase === phase && !isDone;
          const isRunning = current === phase && !isDone && !isFailed;
          const meta = LABELS[phase];

          return (
            <li
              key={phase}
              className={`flex items-center justify-between gap-2 rounded-xl px-2.5 py-2 border transition ${
                isRunning
                  ? "border-sky-400/50 bg-sky-500/12 shadow-[inset_0_1px_0_rgba(125,211,252,0.12)]"
                  : isDone
                  ? "border-emerald-500/25 bg-emerald-500/[0.06]"
                  : isFailed
                  ? "border-amber-500/45 bg-amber-500/10"
                  : "border-white/[0.06] bg-[#0b0c11]/90"
              }`}
            >
              <div className="flex items-center gap-2 min-w-0">
                {isDone ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                ) : isFailed ? (
                  <XCircle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                ) : isRunning ? (
                  <Loader2 className="w-3.5 h-3.5 text-sky-400 animate-spin shrink-0" />
                ) : (
                  <Circle className="w-3.5 h-3.5 text-zinc-700 shrink-0" />
                )}
                <div className="min-w-0">
                  <div
                    className={`text-xs font-semibold truncate ${
                      isRunning || isDone || isFailed ? "text-zinc-100" : "text-zinc-500"
                    }`}
                  >
                    {meta.name}
                  </div>
                  <div className="text-[10px] text-zinc-500 truncate">{meta.hint}</div>
                </div>
              </div>

              {isRunning && attempt && attempt > 0 && (
                <span className="text-[10px] font-mono tabular-nums text-sky-200 bg-sky-500/15 px-1.5 py-0.5 rounded border border-sky-400/30 shrink-0">
                  #{attempt}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
