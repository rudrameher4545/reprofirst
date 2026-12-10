import { useEffect, useRef } from "react";
import {
  Terminal,
  ArrowRight,
  MessageSquareText,
  Lock,
  XCircle,
  CheckCircle2,
  AlertTriangle,
  Dot,
} from "lucide-react";
import type { LogEntry } from "../useRun";

export function LiveLog({ log, isActive = false }: { log: LogEntry[]; isActive?: boolean }) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [log.length]);

  const styleFor = (kind: LogEntry["kind"]) => {
    switch (kind) {
      case "tool":
        return "text-sky-300";
      case "thought":
        return "text-zinc-400";
      case "red":
        return "text-rose-300 font-medium";
      case "green":
        return "text-emerald-300 font-medium";
      case "lock":
        return "text-rose-300 font-medium";
      case "warn":
        return "text-amber-300";
      default:
        return "text-zinc-300";
    }
  };

  const iconFor = (kind: LogEntry["kind"]) => {
    switch (kind) {
      case "tool":
        return <ArrowRight className="w-3 h-3 text-sky-400 shrink-0 mt-0.5" />;
      case "thought":
        return <MessageSquareText className="w-3 h-3 text-zinc-500 shrink-0 mt-0.5" />;
      case "lock":
        return <Lock className="w-3 h-3 text-rose-400 shrink-0 mt-0.5" />;
      case "red":
        return <XCircle className="w-3 h-3 text-rose-400 shrink-0 mt-0.5" />;
      case "green":
        return <CheckCircle2 className="w-3 h-3 text-emerald-400 shrink-0 mt-0.5" />;
      case "warn":
        return <AlertTriangle className="w-3 h-3 text-amber-400 shrink-0 mt-0.5" />;
      default:
        return <Dot className="w-3.5 h-3.5 text-zinc-500 shrink-0 mt-0.5" />;
    }
  };

  return (
    <div className="studio-panel rounded-2xl flex flex-col overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-white/[0.06] bg-[#13141c]">
        <div className="flex items-center gap-2.5 text-xs font-semibold text-zinc-200">
          <div className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-zinc-700" />
            <span className="h-2 w-2 rounded-full bg-zinc-700" />
            <span className="h-2 w-2 rounded-full bg-zinc-700" />
          </div>
          <Terminal className="w-3.5 h-3.5 text-zinc-400" />
          Live Agent Trace
        </div>
        <div className="flex items-center gap-2">
          {isActive && (
            <span className="inline-flex items-center gap-1 text-[10px] font-mono font-semibold text-sky-300">
              <span className="h-1.5 w-1.5 rounded-full bg-sky-400 animate-pulse" />
              LIVE
            </span>
          )}
          <span className="text-[11px] font-mono tabular-nums text-zinc-500">
            {log.length} events
          </span>
        </div>
      </div>

      <div className="h-[390px] overflow-y-auto bg-[#0a0b10] p-3.5 font-mono text-[11.5px] space-y-2 leading-relaxed">
        {log.length === 0 ? (
          <div className="text-zinc-500 h-full flex flex-col items-center justify-center gap-2 text-center px-6">
            <div className="h-10 w-10 rounded-xl bg-zinc-900/90 border border-white/[0.06] flex items-center justify-center">
              <Terminal className="w-4 h-4 text-zinc-500" />
            </div>
            <span className="text-xs text-zinc-400">
              Tool calls, agent reasoning, hash locks, and pytest output stream here in real time.
            </span>
          </div>
        ) : (
          log.map((entry) => (
            <div
              key={entry.id}
              className={`flex items-start gap-2 break-words ${styleFor(entry.kind)}`}
            >
              {iconFor(entry.kind)}
              <span className="min-w-0 flex-1">{entry.text}</span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
