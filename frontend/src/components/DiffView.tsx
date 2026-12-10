import { useState } from "react";
import { Copy, Check, FileDiff } from "lucide-react";

export function DiffView({ diff }: { diff?: string }) {
  const [copied, setCopied] = useState(false);

  if (!diff) return null;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(diff);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-950 overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-zinc-800 bg-zinc-900/70">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
          <FileDiff className="w-4 h-4" />
          Verified Source Patch
        </div>
        <button
          type="button"
          onClick={copy}
          className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-900 hover:bg-zinc-800 px-2 py-1 text-[11px] text-zinc-300 cursor-pointer"
        >
          {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
          {copied ? "Copied" : "Copy diff"}
        </button>
      </div>

      <pre className="p-3.5 text-xs font-mono overflow-x-auto leading-relaxed">
        {diff.split("\n").map((line, i) => (
          <div
            key={i}
            className={
              line.startsWith("+") && !line.startsWith("+++")
                ? "bg-emerald-950/60 text-emerald-300 px-1.5 -mx-1.5 rounded-sm"
                : line.startsWith("-") && !line.startsWith("---")
                ? "bg-red-950/60 text-red-300 px-1.5 -mx-1.5 rounded-sm"
                : line.startsWith("@@")
                ? "text-sky-400"
                : line.startsWith("---") || line.startsWith("+++")
                ? "text-zinc-300 font-semibold"
                : "text-zinc-400"
            }
          >
            {line || " "}
          </div>
        ))}
      </pre>
    </div>
  );
}
