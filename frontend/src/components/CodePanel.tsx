import { Lock, FileCode2 } from "lucide-react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";

type Props = {
  path?: string;
  code?: string;
  lockedHash?: string;
};

export function CodePanel({ path, code, lockedHash }: Props) {
  if (!code) return null;

  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-950 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-zinc-800 bg-zinc-900/70">
        <div className="flex items-center gap-2 text-xs font-semibold text-zinc-200 font-mono">
          <FileCode2 className="w-4 h-4 text-fuchsia-400" />
          {path || "tests/test_reprofirst.py"}
        </div>
        {lockedHash && (
          <span
            title={`SHA-256: ${lockedHash}`}
            className="inline-flex items-center gap-1.5 rounded-md bg-red-950/60 border border-red-800/60 px-2 py-0.5 font-mono text-[11px] text-red-300"
          >
            <Lock className="w-3 h-3" />
            sha256:{lockedHash.slice(0, 12)}
          </span>
        )}
      </div>

      <SyntaxHighlighter
        language="python"
        style={oneDark}
        showLineNumbers
        customStyle={{
          margin: 0,
          borderRadius: 0,
          background: "#09090b",
          fontSize: "0.78rem",
          padding: "1rem",
        }}
      >
        {code}
      </SyntaxHighlighter>
    </div>
  );
}
