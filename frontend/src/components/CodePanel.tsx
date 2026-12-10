import { useState } from "react";
import { Lock, FileCode2, Copy, Check } from "lucide-react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";

type Props = {
  path?: string;
  code?: string;
  lockedHash?: string;
};

export function CodePanel({ path, code, lockedHash }: Props) {
  const [copied, setCopied] = useState(false);

  if (!code) return null;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="repro-code studio-panel rounded-2xl overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-white/[0.06] bg-[#13141c]">
        <div className="flex items-center gap-2 text-xs font-medium text-zinc-200 font-mono min-w-0">
          <FileCode2 className="w-3.5 h-3.5 text-fuchsia-400 shrink-0" />
          <span className="truncate">{path || "tests/test_reprofirst.py"}</span>
        </div>

        <div className="flex items-center gap-2">
          {lockedHash && (
            <span
              title={`SHA-256: ${lockedHash}`}
              className="inline-flex items-center gap-1 rounded-md bg-rose-500/10 border border-rose-500/30 px-2 py-0.5 font-mono text-[11px] text-rose-300"
            >
              <Lock className="w-3 h-3" />
              {lockedHash.slice(0, 10)}
            </span>
          )}
          <button
            type="button"
            onClick={copy}
            className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#09090b] hover:bg-zinc-800 px-2 py-1 text-[11px] text-zinc-300 transition cursor-pointer"
          >
            {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
      </div>

      <div className="overflow-x-auto max-h-[340px] overflow-y-auto">
        <SyntaxHighlighter
          language="python"
          style={oneDark}
          showLineNumbers
          lineNumberStyle={{
            minWidth: "2.25em",
            paddingRight: "1em",
            color: "#52525b",
            userSelect: "none",
          }}
          customStyle={{
            margin: 0,
            borderRadius: 0,
            background: "transparent",
            fontSize: "0.76rem",
            lineHeight: "1.6",
            padding: "0.9rem 1rem",
          }}
        >
          {code}
        </SyntaxHighlighter>
      </div>
    </div>
  );
}
