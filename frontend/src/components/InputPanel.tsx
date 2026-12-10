import { useState } from "react";
import { Play, Sparkles, GitBranch, FolderCode } from "lucide-react";

export type DemoRepo = {
  name: string;
  title: string;
  bug_type: string;
  issue: string;
};

type Props = {
  demos: DemoRepo[];
  repo: string;
  issue: string;
  isActive: boolean;
  apiKeyConfigured: boolean;
  onSelectDemo: (name: string) => void;
  onRepoChange: (repo: string) => void;
  onIssueChange: (issue: string) => void;
  onRunLive: (opts: { repo: string; issueText?: string; issueUrl?: string }) => void;
  onRunDemoReplay: (demoName: string) => void;
};

export function InputPanel({
  demos,
  repo,
  issue,
  isActive,
  apiKeyConfigured,
  onSelectDemo,
  onRepoChange,
  onIssueChange,
  onRunLive,
  onRunDemoReplay,
}: Props) {
  const [mode, setMode] = useState<"demo" | "custom">("demo");
  const [issueUrl, setIssueUrl] = useState("");

  const isSelectedDemo = demos.some((d) => d.name === repo);
  const canRunLive =
    !isActive &&
    Boolean(repo.trim()) &&
    Boolean(issue.trim() || issueUrl.trim());

  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-900/80 p-4 space-y-4">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
          Target Repository
        </span>
        <div className="inline-flex rounded-lg bg-zinc-950 p-0.5 border border-zinc-800 text-xs">
          <button
            type="button"
            onClick={() => setMode("demo")}
            className={`px-2.5 py-1 rounded-md flex items-center gap-1 transition ${
              mode === "demo"
                ? "bg-zinc-800 text-zinc-100 font-medium"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <FolderCode className="w-3.5 h-3.5" />
            Demos
          </button>
          <button
            type="button"
            onClick={() => setMode("custom")}
            className={`px-2.5 py-1 rounded-md flex items-center gap-1 transition ${
              mode === "custom"
                ? "bg-zinc-800 text-zinc-100 font-medium"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <GitBranch className="w-3.5 h-3.5" />
            GitHub / Path
          </button>
        </div>
      </div>

      {mode === "demo" ? (
        <div className="space-y-2">
          <select
            className="w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-2.5 text-sm text-zinc-100 focus:border-sky-500 focus:outline-none"
            value={isSelectedDemo ? repo : ""}
            onChange={(e) => onSelectDemo(e.target.value)}
            disabled={isActive}
          >
            <option value="">Choose a demo repository…</option>
            {demos.map((d) => (
              <option key={d.name} value={d.name}>
                {d.title} — {d.bug_type}
              </option>
            ))}
          </select>
        </div>
      ) : (
        <div className="space-y-2">
          <input
            type="text"
            className="w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 focus:border-sky-500 focus:outline-none font-mono"
            placeholder="https://github.com/owner/repo or /local/path"
            value={repo}
            onChange={(e) => onRepoChange(e.target.value)}
            disabled={isActive}
          />
          <input
            type="text"
            className="w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 focus:border-sky-500 focus:outline-none font-mono"
            placeholder="Optional GitHub issue URL (or paste text below)"
            value={issueUrl}
            onChange={(e) => setIssueUrl(e.target.value)}
            disabled={isActive}
          />
        </div>
      )}

      <div className="space-y-1.5">
        <label className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
          Bug Report / Stack Trace
        </label>
        <textarea
          className="w-full h-44 rounded-xl border border-zinc-700 bg-zinc-950 p-3 font-mono text-xs leading-relaxed text-zinc-200 placeholder:text-zinc-600 focus:border-sky-500 focus:outline-none resize-none"
          placeholder="Paste a bug description, repro steps, or Python traceback…"
          value={issue}
          onChange={(e) => onIssueChange(e.target.value)}
          disabled={isActive}
        />
      </div>

      <div className="space-y-2">
        <button
          type="button"
          disabled={!canRunLive}
          onClick={() =>
            onRunLive({
              repo,
              issueText: issue.trim() || undefined,
              issueUrl: mode === "custom" ? issueUrl.trim() || undefined : undefined,
            })
          }
          className="w-full flex items-center justify-center gap-2 rounded-xl bg-sky-600 hover:bg-sky-500 active:bg-sky-700 px-4 py-2.5 text-sm font-semibold text-white transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
        >
          <Play className="w-4 h-4 fill-current" />
          {isActive ? "Running Pipeline…" : "Run ReproFirst (Claude)"}
        </button>

        {isSelectedDemo && (
          <button
            type="button"
            disabled={isActive}
            onClick={() => onRunDemoReplay(repo)}
            className="w-full flex items-center justify-center gap-2 rounded-xl border border-zinc-700 bg-zinc-950 hover:bg-zinc-800 px-4 py-2 text-xs font-medium text-zinc-200 transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-400" />
            Demo Replay (Real Pytest · No API Key Needed)
          </button>
        )}

        {!apiKeyConfigured && (
          <p className="text-[11px] text-amber-400/90 leading-snug">
            <code>ANTHROPIC_API_KEY</code> is not set in <code>.env</code>. Add your key for live Claude runs, or click <b>Demo Replay</b> to execute real pytest &amp; guardrails offline.
          </p>
        )}
      </div>
    </div>
  );
}
