import { motion, AnimatePresence } from "framer-motion";
import { ShieldCheck, Flame, Timer, AlertTriangle, Sparkles } from "lucide-react";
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
  { bg: string; border: string; label: string; sub: string }
> = {
  idle: {
    bg: "bg-zinc-900",
    border: "border-zinc-800",
    label: "READY",
    sub: "Select a demo repo or paste a bug report to begin",
  },
  running: {
    bg: "bg-zinc-800",
    border: "border-sky-500/40",
    label: "WORKING",
    sub: "Exploring repository and reproducing the bug in sandbox…",
  },
  red: {
    bg: "bg-gradient-to-br from-red-600 to-rose-700",
    border: "border-red-400/50",
    label: "RED",
    sub: "Bug reproduced — failing test verified & SHA-256 locked",
  },
  green: {
    bg: "bg-gradient-to-br from-emerald-600 to-teal-700",
    border: "border-emerald-400/50",
    label: "GREEN",
    sub: "Patch verified — locked test passes with zero regressions",
  },
  failed: {
    bg: "bg-gradient-to-br from-amber-600 to-orange-700",
    border: "border-amber-400/50",
    label: "STOPPED",
    sub: "Pipeline halted — inspect trace and report for details",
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
        initial={{ scale: 0.96, opacity: 0, y: 6 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 1.02, opacity: 0, y: -6 }}
        transition={{ duration: 0.32, ease: "easeOut" }}
        className={`${st.bg} border ${st.border} rounded-2xl p-6 text-white shadow-2xl`}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              {status === "red" && <Flame className="w-8 h-8 text-red-100" />}
              {status === "green" && <ShieldCheck className="w-8 h-8 text-emerald-100" />}
              {status === "failed" && <AlertTriangle className="w-8 h-8 text-amber-100" />}
              {status === "running" && <Sparkles className="w-7 h-7 text-sky-300 animate-pulse" />}
              <div className="text-5xl font-black tracking-tight">{st.label}</div>
            </div>
            <div className="mt-1.5 text-sm sm:text-base text-white/90">
              {finalStatus && status === "failed" ? `${finalStatus} — ${st.sub}` : st.sub}
            </div>
          </div>

          {elapsedSec > 0 && (
            <div className="inline-flex items-center gap-1.5 rounded-xl bg-black/25 backdrop-blur px-3 py-1.5 font-mono text-sm text-white/95 shrink-0">
              <Timer className="w-4 h-4 opacity-80" />
              {elapsedSec.toFixed(1)}s
            </div>
          )}
        </div>

        {/* Polish item 1: Last 10 lines of RED output when RED */}
        {status === "red" && redTail && (
          <div className="mt-4 rounded-xl bg-black/35 border border-white/15 p-3">
            {redReason && (
              <div className="text-xs font-medium text-red-100 mb-2">{redReason}</div>
            )}
            <pre className="font-mono text-[11px] leading-relaxed text-red-50/95 overflow-x-auto whitespace-pre-wrap">
              {redTail}
            </pre>
          </div>
        )}

        {/* Polish item 2: Prominent regression summary on GREEN */}
        {status === "green" && greenSummary && (
          <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl bg-black/25 border border-white/15 px-4 py-3">
            <span className="text-2xl font-extrabold tracking-tight">
              {greenSummary.passed} passed, {greenSummary.newFailures.length} new failures
            </span>
            {typeof greenSummary.baselinePassed === "number" && (
              <span className="text-xs font-mono bg-white/15 rounded-lg px-2.5 py-1">
                baseline {greenSummary.baselinePassed} → now {greenSummary.passed} (+
                {Math.max(0, greenSummary.passed - greenSummary.baselinePassed)} repro)
              </span>
            )}
          </div>
        )}

        {status === "failed" && error && (
          <div className="mt-4 rounded-xl bg-black/30 border border-white/15 p-3 font-mono text-xs text-amber-50">
            {error}
          </div>
        )}
      </motion.div>
    </AnimatePresence>
  );
}
