import { FileSearch } from "lucide-react";
import type { UnderstandSummary } from "../useRun";

export function IssueSummary({ summary }: { summary?: UnderstandSummary }) {
  if (!summary) return null;

  return (
    <div className="studio-panel rounded-2xl p-4 space-y-3">
      <div className="flex items-center gap-2 text-xs font-semibold text-zinc-200">
        <FileSearch className="w-3.5 h-3.5 text-sky-400" />
        Parsed Specification
      </div>

      {summary.summary && (
        <p className="text-xs text-zinc-300 leading-relaxed">{summary.summary}</p>
      )}

      <div className="space-y-2 text-xs">
        {summary.expected && (
          <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/25 p-2.5">
            <span className="font-semibold text-emerald-300 block mb-0.5 text-[11px]">
              Expected
            </span>
            <span className="text-zinc-200 leading-snug">{summary.expected}</span>
          </div>
        )}
        {summary.actual && (
          <div className="rounded-xl bg-red-500/10 border border-red-500/25 p-2.5">
            <span className="font-semibold text-red-300 block mb-0.5 text-[11px]">
              Actual
            </span>
            <span className="text-zinc-200 leading-snug">{summary.actual}</span>
          </div>
        )}
        {summary.suspected_files && summary.suspected_files.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-0.5">
            {summary.suspected_files.map((f) => (
              <span
                key={f}
                className="rounded-md bg-[#09090b] border border-zinc-800 px-2 py-0.5 font-mono text-[11px] text-zinc-300"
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
