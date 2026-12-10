import { useEffect, useRef } from "react";
import { Terminal } from "lucide-react";
import type { LogEntry } from "../useRun";

export function LiveLog({ log }: { log: LogEntry[] }) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [log.length]);

  const colorFor = (kind: LogEntry["kind"]) => {
    switch (kind) {
      case "tool":
        return "text-sky-300";
      case "thought":
        return "text-zinc-400 italic";
      case "red":
        return "text-red-400 font-semibold";
      case "green":
        return "text-emerald-400 font-semibold";
      case "lock":
        return "text-rose-300 font-semibold";
      case "warn":
        return "text-amber-300";
      default:
        return "text-zinc-300";
    }
  };

  const prefixFor = (kind: LogEntry["kind"]) => {
    switch (kind) {
      case "tool":
        return "→ ";
      case "thought":
        return "💭 ";
      case "lock":
        return "🔒 ";
      case "red":
        return "✖ ";
      case "green":
        return "✔ ";
      case "warn":
        return "⚠ ";
      default:
        return "• ";
    }
  };

  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-950 flex flex-col overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-zinc-800 bg-zinc-900/70">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
          <Terminal className="w-3.5 h-3.5 text-zinc-400" />
          Live Agent Trace
        </div>
        <span className="text-[11px] font-mono text-zinc-500">{log.length} events</span>
      </div>

      <div className="h-[340px] overflow-y-auto p-3.5 font-mono text-xs space-y-1.5 leading-relaxed">
        {log.length === 0 ? (
          <div className="text-zinc-600 h-full flex items-center justify-center">
            Waiting for run events…
          </div>
        ) : (
          log.map((entry) => (
            <div key={entry.id} className={`${colorFor(entry.kind)} break-words`}>
              <span className="select-none opacity-80">{prefixFor(entry.kind)}</span>
              {entry.text}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
