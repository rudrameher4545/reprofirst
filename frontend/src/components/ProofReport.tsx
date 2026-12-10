import { Download, FileJson, ShieldCheck, Coins, Clock } from "lucide-react";
import type { FinalReport } from "../useRun";

export function ProofReport({
  report,
  runId,
}: {
  report?: FinalReport;
  runId?: string;
}) {
  if (!report || !runId) return null;

  const isFixed = report.status === "FIXED";
  const tokens = report.tokens;

  return (
    <div
      className={`rounded-2xl border p-4 space-y-4 ${
        isFixed
          ? "border-emerald-800/60 bg-emerald-950/20"
          : "border-amber-800/60 bg-amber-950/20"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-bold text-zinc-100">
          <ShieldCheck
            className={`w-4 h-4 ${isFixed ? "text-emerald-400" : "text-amber-400"}`}
          />
          Proof Report · <span className="font-mono">{report.status}</span>
        </div>
        <span className="font-mono text-[11px] text-zinc-400">run #{runId}</span>
      </div>

      {report.fix_summary && (
        <p className="text-xs text-zinc-300 leading-relaxed">{report.fix_summary}</p>
      )}
      {report.why && !isFixed && (
        <p className="text-xs text-amber-200/90 leading-relaxed">{report.why}</p>
      )}

      <div className="grid grid-cols-3 gap-2 text-xs">
        <div className="rounded-xl bg-zinc-950/80 border border-zinc-800 p-2.5">
          <div className="flex items-center gap-1 text-zinc-500 text-[11px]">
            <Clock className="w-3 h-3" /> Elapsed
          </div>
          <div className="font-mono font-semibold text-zinc-100 mt-0.5">
            {(report.elapsed_seconds ?? 0).toFixed(1)}s
          </div>
        </div>

        <div className="rounded-xl bg-zinc-950/80 border border-zinc-800 p-2.5">
          <div className="text-zinc-500 text-[11px]">Tokens</div>
          <div className="font-mono font-semibold text-zinc-100 mt-0.5">
            {tokens ? `${((tokens.input + tokens.output) / 1000).toFixed(1)}k` : "—"}
          </div>
        </div>

        <div className="rounded-xl bg-zinc-950/80 border border-zinc-800 p-2.5">
          <div className="flex items-center gap-1 text-zinc-500 text-[11px]">
            <Coins className="w-3 h-3" /> Est. Cost
          </div>
          <div className="font-mono font-semibold text-zinc-100 mt-0.5">
            {tokens ? `$${tokens.estimated_cost_usd.toFixed(4)}` : "—"}
          </div>
        </div>
      </div>

      <div className="flex gap-2">
        <a
          href={`/api/runs/${runId}/report.md`}
          download={`reprofirst-proof-${runId}.md`}
          className="flex-1 flex items-center justify-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 px-3 py-2 text-xs font-semibold text-white transition"
        >
          <Download className="w-3.5 h-3.5" />
          Download Proof Report (.md)
        </a>
        <a
          href={`/api/runs/${runId}/report`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-900 hover:bg-zinc-800 px-3 py-2 text-xs font-medium text-zinc-200 transition"
        >
          <FileJson className="w-3.5 h-3.5" />
          JSON
        </a>
      </div>
    </div>
  );
}
