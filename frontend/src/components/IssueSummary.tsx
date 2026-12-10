import { FileSearch } from "lucide-react";
import type { UnderstandSummary } from "../useRun";

export function IssueSummary({ summary }: { summary?: UnderstandSummary }) {
  if (!summary) return null;

  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-900/80 p-4 space-y-3">
      <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-400">
        <FileSearch className="w-4 h-4" />
        Parsed Specification
      </div>

      {summary.summary && (
        <p className="text-sm text-zinc-200 leading-snug">{summary.summary}</p>
      )}

      <div className="space-y-2 text-xs">
        {summary.expected && (
          <div className="rounded-lg bg-emerald-950/40 border border-emerald-900/60 p-2.5">
            <span className="font-semibold text-emerald-400 block mb-0.5">Expected</span>
            <span className="text-zinc-200">{summary.expected}</span>
          </div>
        )}
        {summary.actual && (
          <div className="rounded-lg bg-red-950/40 border border-red-900/60 p-2.5">
            <span className="font-semibold text-red-400 block mb-0.5">Actual</span>
            <span className="text-zinc-200">{summary.actual}</span>
          </div>
        )}
        {summary.suspected_files && summary.suspected_files.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {summary.suspected_files.map((f) => (
              <span
                key={f}
                className="rounded-md bg-zinc-950 border border-zinc-800 px-2 py-0.5 font-mono text-[11px] text-zinc-300"
              >
                {f}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
