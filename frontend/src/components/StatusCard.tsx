import { motion, AnimatePresence } from "framer-motion";
import {
  ShieldCheck,
  Flame,
  Timer,
  AlertTriangle,
  Loader2,
  Lock,
  ArrowRight,
  TestTube2,
  Wrench,
} from "lucide-react";
import type { Status } from "../useRun";

type Props = {
  status: Status;
  elapsedSec: number;
  redOutput?: string;
  redReason?: string;
  greenSummary?: {
    passed: number;
    baselinePassed?: number;
    newFailures: string[];
  };
  error?: string;
  finalStatus?: string;
};

const STYLE: Record<
  Status,
  { surface: string; label: string; sub: string; pill: string; pillText: string }
> = {
  idle: {
    surface:
      "bg-gradient-to-br from-[#161822] via-[#12131b] to-[#0f1017] border-white/[0.09] shadow-[inset_0_1px_0_rgba(255,255,255,0.06),0_18px_40px_-18px_rgba(0,0,0,0.8)]",
    label: "READY",
    sub: "Reproduce the bug first, lock the test, then verify the fix.",
    pill: "bg-zinc-800/80 border-zinc-700/80 text-zinc-300",
    pillText: "AWAITING RUN",
  },
  running: {
    surface:
      "bg-gradient-to-br from-[#131d2e] via-[#101726] to-[#0d121d] border-sky-400/35 shadow-[inset_0_1px_0_rgba(125,211,252,0.16),0_18px_44px_-16px_rgba(14,165,233,0.3)]",
    label: "WORKING",
    sub: "Exploring codebase & executing isolated pytest checks…",
    pill: "bg-sky-500/15 border-sky-400/35 text-sky-200",
    pillText: "PIPELINE ACTIVE",
  },
  red: {
    surface:
      "bg-gradient-to-br from-[#dc2626] via-[#be123c] to-[#881337] border-rose-300/45 shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_20px_50px_-16px_rgba(225,29,72,0.55)]",
    label: "RED",
    sub: "Bug reproduced — failing test verified & SHA-256 locked",
    pill: "bg-black/30 border-white/20 text-rose-100",
    pillText: "PROOF OF BUG",
  },
  green: {
    surface:
      "bg-gradient-to-br from-[#059669] via-[#047857] to-[#065f46] border-emerald-300/45 shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_20px_50px_-16px_rgba(16,185,129,0.5)]",
    label: "GREEN",
    sub: "Patch verified — locked test passes with zero regressions",
    pill: "bg-black/25 border-white/20 text-emerald-100",
    pillText: "VERIFIED FIX",
  },
  failed: {
    surface:
      "bg-gradient-to-br from-[#d97706] via-[#b45309] to-[#78350f] border-amber-300/45 shadow-[inset_0_1px_0_rgba(255,255,255,0.2),0_20px_48px_-16px_rgba(217,119,6,0.45)]",
    label: "STOPPED",
    sub: "Pipeline halted — review trace and proof report below",
    pill: "bg-black/30 border-white/20 text-amber-100",
    pillText: "HALTED",
  },
};

export function StatusCard({
  status,
  elapsedSec,
  redOutput,
  redReason,
  greenSummary,
  error,
  finalStatus,
}: Props) {
  const st = STYLE[status];
  const redTail = redOutput
    ? redOutput.trim().split("\n").slice(-10).join("\n")
    : undefined;

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={status}
        initial={{ scale: 0.985, opacity: 0, y: 4 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 1.01, opacity: 0, y: -4 }}
        transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className={`relative overflow-hidden border rounded-2xl p-5 sm:p-6 text-white ${st.surface}`}
      >
        {/* Subtle engineered grid texture on active RED/GREEN hero */}
        {(status === "red" || status === "green") && (
          <div
            className="pointer-events-none absolute inset-0 opacity-[0.07]"
            style={{
              backgroundImage:
                "linear-gradient(to right, #fff 1px, transparent 1px), linear-gradient(to bottom, #fff 1px, transparent 1px)",
              backgroundSize: "24px 24px",
            }}
          />
        )}

        <div className="relative space-y-4">
          {/* Top badge & elapsed timer */}
          <div className="flex items-center justify-between gap-3">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-mono font-semibold tracking-wider ${st.pill}`}
            >
              {status === "red" && <Lock className="w-3 h-3" />}
              {status === "green" && <ShieldCheck className="w-3 h-3" />}
              {status === "running" && <Loader2 className="w-3 h-3 animate-spin" />}
              {st.pillText}
            </span>

            {elapsedSec > 0 && (
              <div className="inline-flex items-center gap-1.5 rounded-full bg-black/30 border border-white/15 px-3 py-1 font-mono text-xs tabular-nums text-white/95">
                <Timer className="w-3.5 h-3.5 opacity-80" />
                {elapsedSec.toFixed(1)}s
              </div>
            )}
          </div>

          {/* Main state heading */}
          <div>
            <div className="flex items-center gap-3">
              {status === "red" && <Flame className="w-8 h-8 text-rose-100 shrink-0" />}
              {status === "green" && <ShieldCheck className="w-8 h-8 text-emerald-100 shrink-0" />}
              {status === "failed" && <AlertTriangle className="w-8 h-8 text-amber-100 shrink-0" />}
              {status === "running" && <Loader2 className="w-7 h-7 text-sky-300 animate-spin shrink-0" />}
              <div className="text-4xl sm:text-[42px] font-bold tracking-tight leading-none">
                {st.label}
              </div>
            </div>
            <p className="mt-2 text-sm text-white/85 leading-snug">
              {finalStatus && status === "failed" ? `${finalStatus} — ${st.sub}` : st.sub}
            </p>
          </div>

          {/* Inviting 3-step visual workflow preview when idle */}
          {status === "idle" && (
            <div className="grid grid-cols-3 gap-2 pt-1">
              <div className="rounded-xl bg-[#0b0c11]/90 border border-rose-500/20 p-2.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-rose-300">
                  <TestTube2 className="w-3.5 h-3.5" />
                  1. Prove RED
                </div>
                <p className="mt-1 text-[11px] text-zinc-400 leading-snug">
                  Writes a failing pytest for the exact issue.
                </p>
              </div>
              <div className="rounded-xl bg-[#0b0c11]/90 border border-zinc-700/60 p-2.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-zinc-200">
                  <Lock className="w-3.5 h-3.5 text-amber-300" />
                  2. SHA-256 Lock
                </div>
                <p className="mt-1 text-[11px] text-zinc-400 leading-snug">
                  Freezes all tests so the AI cannot cheat.
                </p>
              </div>
              <div className="rounded-xl bg-[#0b0c11]/90 border border-emerald-500/20 p-2.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-300">
                  <Wrench className="w-3.5 h-3.5" />
                  3. Ship GREEN
                </div>
                <p className="mt-1 text-[11px] text-zinc-400 leading-snug">
                  Patches root cause with 0 regressions.
                </p>
              </div>
            </div>
          )}

          {/* RED failing assertion excerpt */}
          {status === "red" && redTail && (
            <div className="rounded-xl bg-black/35 border border-white/15 p-3.5">
              {redReason && (
                <div className="text-xs font-medium text-rose-100 mb-2">{redReason}</div>
              )}
              <pre className="font-mono text-[11px] leading-relaxed text-rose-50/95 overflow-x-auto whitespace-pre-wrap">
                {redTail}
              </pre>
            </div>
          )}

          {/* GREEN regression proof summary */}
          {status === "green" && greenSummary && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-black/25 border border-white/20 px-4 py-3">
              <div className="flex items-center gap-2 text-lg sm:text-xl font-bold tracking-tight tabular-nums">
                <span>{greenSummary.passed} passed</span>
                <span className="opacity-50">·</span>
                <span>{greenSummary.newFailures.length} new failures</span>
              </div>
              {typeof greenSummary.baselinePassed === "number" && (
                <span className="inline-flex items-center gap-1.5 text-[11px] font-mono tabular-nums bg-white/15 rounded-lg px-2.5 py-1">
                  baseline {greenSummary.baselinePassed}
                  <ArrowRight className="w-3 h-3" />
                  {greenSummary.passed} (+
                  {Math.max(0, greenSummary.passed - greenSummary.baselinePassed)} repro)
                </span>
              )}
            </div>
          )}

          {status === "failed" && error && (
            <div className="rounded-xl bg-black/30 border border-white/15 p-3 font-mono text-xs text-amber-50 break-words">
              {error}
            </div>
          )}
        </div>
      </motion.div>
    </AnimatePresence>
  );
}
