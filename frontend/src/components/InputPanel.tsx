import { useState } from "react";
import {
  Play,
  Sparkles,
  GitBranch,
  FolderCode,
  KeyRound,
  ShoppingBag,
  CalendarClock,
  FileSpreadsheet,
  Code2,
} from "lucide-react";
import type { ProviderId } from "./SettingsModal";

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
  activeProvider: ProviderId;
  activeModel: string;
  apiKeyConfigured: boolean;
  onSelectDemo: (name: string) => void;
  onRepoChange: (repo: string) => void;
  onIssueChange: (issue: string) => void;
  onRunLive: (opts: { repo: string; issueText?: string; issueUrl?: string }) => void;
  onRunDemoReplay: (demoName: string) => void;
  onOpenSettings: () => void;
};

const PROVIDER_SHORT: Record<ProviderId, string> = {
  anthropic: "Claude",
  gemini: "Gemini",
  deepseek: "DeepSeek",
};

function DemoIcon({ name, active }: { name: string; active: boolean }) {
  const cls = `w-4 h-4 shrink-0 ${active ? "text-sky-300" : "text-zinc-400"}`;
  if (name === "shopping_cart") return <ShoppingBag className={cls} />;
  if (name === "date_utils") return <CalendarClock className={cls} />;
  if (name === "csv_parser") return <FileSpreadsheet className={cls} />;
  return <Code2 className={cls} />;
}

export function InputPanel({
  demos,
  repo,
  issue,
  isActive,
  activeProvider,
  activeModel,
  apiKeyConfigured,
  onSelectDemo,
  onRepoChange,
  onIssueChange,
  onRunLive,
  onRunDemoReplay,
  onOpenSettings,
}: Props) {
  const [mode, setMode] = useState<"demo" | "custom">("demo");
  const [issueUrl, setIssueUrl] = useState("");

  const isSelectedDemo = demos.some((d) => d.name === repo);
  const canRunLive =
    !isActive &&
    Boolean(repo.trim()) &&
    Boolean(issue.trim() || issueUrl.trim());

  return (
    <div className="studio-panel rounded-2xl p-4 space-y-4">
      {/* Mode switcher */}
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-zinc-100">Repository</span>
        <div className="inline-flex rounded-lg bg-[#0b0c11] p-0.5 border border-white/[0.07] text-xs">
          <button
            type="button"
            onClick={() => setMode("demo")}
            className={`px-2.5 py-1 rounded-md flex items-center gap-1.5 transition cursor-pointer ${
              mode === "demo"
                ? "bg-zinc-800 text-zinc-100 font-medium shadow-xs"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <FolderCode className="w-3.5 h-3.5" />
            Demos
          </button>
          <button
            type="button"
            onClick={() => setMode("custom")}
            className={`px-2.5 py-1 rounded-md flex items-center gap-1.5 transition cursor-pointer ${
              mode === "custom"
                ? "bg-zinc-800 text-zinc-100 font-medium shadow-xs"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <GitBranch className="w-3.5 h-3.5" />
            Custom
          </button>
        </div>
      </div>

      {mode === "demo" ? (
        <div className="space-y-2">
          {demos.map((d) => {
            const active = repo === d.name;
            return (
              <button
                key={d.name}
                type="button"
                disabled={isActive}
                onClick={() => onSelectDemo(d.name)}
                className={`w-full rounded-xl border px-3 py-2.5 text-left transition flex items-center justify-between gap-2.5 cursor-pointer disabled:opacity-50 ${
                  active
                    ? "border-sky-400/50 bg-sky-500/12 text-zinc-100 shadow-[inset_0_1px_0_rgba(125,211,252,0.14)]"
                    : "border-white/[0.06] bg-[#0b0c11]/90 text-zinc-300 hover:border-white/[0.14] hover:bg-[#11131b]"
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <div
                    className={`h-8 w-8 rounded-lg flex items-center justify-center border shrink-0 ${
                      active
                        ? "bg-sky-500/15 border-sky-400/30"
                        : "bg-zinc-900 border-white/[0.06]"
                    }`}
                  >
                    <DemoIcon name={d.name} active={active} />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs font-semibold truncate">{d.title}</div>
                    <div className="text-[11px] text-zinc-400 truncate">{d.bug_type}</div>
                  </div>
                </div>
                {d.name === "shopping_cart" && (
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 shrink-0">
                    Main
                  </span>
                )}
              </button>
            );
          })}
        </div>
      ) : (
        <div className="space-y-2">
          <input
            type="text"
            className="studio-inset w-full rounded-xl px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-sky-500/70 focus:outline-none font-mono"
            placeholder="https://github.com/owner/repo or /local/path"
            value={repo}
            onChange={(e) => onRepoChange(e.target.value)}
            disabled={isActive}
          />
          <input
            type="text"
            className="studio-inset w-full rounded-xl px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-sky-500/70 focus:outline-none font-mono"
            placeholder="Optional GitHub Issue URL"
            value={issueUrl}
            onChange={(e) => setIssueUrl(e.target.value)}
            disabled={isActive}
          />
        </div>
      )}

      {/* Bug Report */}
      <div className="space-y-1.5">
        <label className="text-xs font-semibold text-zinc-100 block">
          Bug Report or Traceback
        </label>
        <textarea
          className="studio-inset w-full h-36 rounded-xl p-3 font-mono text-xs leading-relaxed text-zinc-200 placeholder:text-zinc-600 focus:border-sky-500/70 focus:outline-none resize-none"
          placeholder="Paste a bug description, expected vs actual behavior, or Python stack trace…"
          value={issue}
          onChange={(e) => onIssueChange(e.target.value)}
          disabled={isActive}
        />
      </div>

      {/* Actions */}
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
          className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-b from-sky-400 to-sky-500 hover:from-sky-300 hover:to-sky-400 active:scale-[0.99] px-4 py-2.5 text-xs font-bold text-zinc-950 transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-[inset_0_1px_0_rgba(255,255,255,0.4),0_8px_20px_-6px_rgba(56,189,248,0.5)]"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          {isActive
            ? "Running Pipeline…"
            : `Run with ${PROVIDER_SHORT[activeProvider]}`}
        </button>

        {isSelectedDemo && (
          <button
            type="button"
            disabled={isActive}
            onClick={() => onRunDemoReplay(repo)}
            className="w-full flex items-center justify-center gap-2 rounded-xl border border-white/[0.08] bg-[#0b0c11] hover:bg-zinc-800/80 hover:border-white/[0.14] active:scale-[0.99] px-3.5 py-2 text-xs font-medium text-zinc-200 transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-400" />
            Demo Replay (Real Pytest · Offline)
          </button>
        )}

        {!apiKeyConfigured ? (
          <button
            type="button"
            onClick={onOpenSettings}
            className="w-full flex items-center justify-between gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 hover:bg-amber-500/15 px-3 py-2 text-left text-[11px] text-amber-200 transition cursor-pointer"
          >
            <span className="flex items-center gap-1.5">
              <KeyRound className="w-3.5 h-3.5 text-amber-300 shrink-0" />
              Add {PROVIDER_SHORT[activeProvider]} API key
            </span>
            <span className="font-semibold underline underline-offset-2">Settings</span>
          </button>
        ) : (
          <div className="flex items-center justify-between text-[11px] text-zinc-500 px-0.5">
            <span>Active model</span>
            <span className="font-mono text-zinc-300 truncate max-w-[175px]">{activeModel}</span>
          </div>
        )}
      </div>
    </div>
  );
}
