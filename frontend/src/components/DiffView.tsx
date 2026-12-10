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
    <div className="studio-panel rounded-2xl overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-white/[0.06] bg-[#13141c]">
        <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
          <FileDiff className="w-3.5 h-3.5" />
          Verified Source Patch
        </div>
        <button
          type="button"
          onClick={copy}
          className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#09090b] hover:bg-zinc-800 px-2 py-1 text-[11px] text-zinc-300 transition cursor-pointer"
        >
          {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
          {copied ? "Copied" : "Copy diff"}
        </button>
      </div>

      <pre className="p-3.5 text-xs font-mono overflow-x-auto max-h-[340px] overflow-y-auto leading-relaxed">
        {diff.split("\n").map((line, i) => (
          <div
            key={i}
            className={
              line.startsWith("+") && !line.startsWith("+++")
                ? "bg-emerald-500/15 text-emerald-300 px-2 -mx-2 rounded-xs"
                : line.startsWith("-") && !line.startsWith("---")
                ? "bg-red-500/15 text-red-300 px-2 -mx-2 rounded-xs"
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
