import { useEffect, useState } from "react";
import { Cpu, Box, Settings, FileDiff, FileCode2, Flame } from "lucide-react";
import { useRun } from "./useRun";
import { ReproFirstLogo } from "./components/Logo";
import { InputPanel, type DemoRepo } from "./components/InputPanel";
import { IssueSummary } from "./components/IssueSummary";
import { PhaseTimeline } from "./components/PhaseTimeline";
import { LiveLog } from "./components/LiveLog";
import { StatusCard } from "./components/StatusCard";
import { CodePanel } from "./components/CodePanel";
import { DiffView } from "./components/DiffView";
import { ProofReport } from "./components/ProofReport";
import {
  SettingsModal,
  type AppSettings,
  type ProviderId,
} from "./components/SettingsModal";

const PROVIDER_LABELS: Record<ProviderId, string> = {
  anthropic: "Claude",
  gemini: "Gemini",
  deepseek: "DeepSeek",
};

const PROVIDER_ICON_COLOR: Record<ProviderId, string> = {
  anthropic: "text-amber-400",
  gemini: "text-sky-400",
  deepseek: "text-indigo-400",
};

type ArtifactTab = "test" | "diff" | "red";

export default function App() {
  const { state, start, startDemoReplay } = useRun();
  const [demos, setDemos] = useState<DemoRepo[]>([]);
  const [appSettings, setAppSettings] = useState<AppSettings | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [repo, setRepo] = useState("");
  const [issue, setIssue] = useState("");
  const [artifactTab, setArtifactTab] = useState<ArtifactTab>("test");

  useEffect(() => {
    fetch("/api/demo-repos")
      .then((r) => r.json())
      .then((items: DemoRepo[]) => {
        setDemos(items);
        if (items.length > 0) {
          setRepo(items[0].name);
          setIssue(items[0].issue);
        }
      })
      .catch(() => {});

    fetch("/api/settings")
      .then((r) => r.json())
      .then(setAppSettings)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (state.diff) {
      setArtifactTab("diff");
    } else if (state.testCode) {
      setArtifactTab("test");
    }
  }, [state.diff, state.testCode]);

  const handleSelectDemo = (name: string) => {
    setRepo(name);
    const found = demos.find((d) => d.name === name);
    setIssue(found?.issue ?? "");
  };

  const activeProvider: ProviderId = appSettings?.provider || "anthropic";
  const activeModel = appSettings?.model || "claude-sonnet-4-5-20250929";
  const activeProviderInfo = appSettings?.providers.find((p) => p.id === activeProvider);
  const apiKeyConfigured = activeProviderInfo?.configured ?? false;

  const hasArtifacts = Boolean(state.testCode || state.diff || state.redOutput);

  // Subtle state-reactive atmospheric horizon behind the top viewport
  const ambientGlow =
    state.status === "green"
      ? "radial-gradient(ellipse 75% 42% at 68% -8%, rgba(16, 185, 129, 0.17), transparent 72%)"
      : state.status === "red"
      ? "radial-gradient(ellipse 75% 42% at 68% -8%, rgba(244, 63, 94, 0.2), transparent 72%)"
      : state.status === "running"
      ? "radial-gradient(ellipse 75% 42% at 50% -8%, rgba(56, 189, 248, 0.14), transparent 72%)"
      : "radial-gradient(ellipse 75% 40% at 50% -10%, rgba(99, 102, 241, 0.1), transparent 70%)";

  return (
    <div className="relative min-h-screen bg-[#08090d] bg-studio-grid text-zinc-100 overflow-x-hidden">
      {/* Reactive top ambient wash */}
      <div
        className="pointer-events-none fixed inset-0 transition-all duration-700"
        style={{ background: ambientGlow }}
      />

      {/* Header */}
      <header className="relative z-20 border-b border-white/[0.07] bg-[#08090d]/80 backdrop-blur-md sticky top-0">
        <div className="max-w-[1520px] mx-auto px-5 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
          {/* Bespoke Brand Lockup */}
          <div className="flex items-center gap-3.5">
            <ReproFirstLogo size={40} />
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-[19px] font-bold tracking-tight leading-none">
                  <span className="text-white">Repro</span>
                  <span className="text-emerald-400">First</span>
                </h1>
                <span className="inline-flex items-center gap-1.5 text-[10px] font-mono font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-white/[0.04] text-zinc-300 border border-white/[0.08]">
                  <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
                  RED → GREEN
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                </span>
              </div>
              <p className="mt-1 text-xs text-zinc-400">
                Don&apos;t trust the AI patch. Watch the test go red, then green.
              </p>
            </div>
          </div>

          {/* Right Controls: Provider Pill + Sandbox + Settings */}
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              type="button"
              onClick={() => setSettingsOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl border border-white/[0.08] bg-[#12131a] hover:border-white/[0.16] hover:bg-[#171923] px-3 py-1.5 text-zinc-200 transition cursor-pointer shadow-xs"
              title="Switch AI provider or model"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  apiKeyConfigured ? "bg-emerald-400" : "bg-amber-400"
                }`}
              />
              <Cpu className={`w-3.5 h-3.5 ${PROVIDER_ICON_COLOR[activeProvider]}`} />
              <span className="font-semibold">{PROVIDER_LABELS[activeProvider]}</span>
              <span className="text-zinc-600">/</span>
              <span className="font-mono text-[11px] text-zinc-300">{activeModel}</span>
            </button>

            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-[#12131a] px-3 py-1.5 text-zinc-300 font-mono text-[11px]">
              <Box className="w-3.5 h-3.5 text-emerald-400" />
              {state.sandboxBackend || (appSettings?.docker_available ? "docker" : "local")}
            </span>

            <button
              type="button"
              onClick={() => setSettingsOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.1] bg-[#161822] hover:border-sky-400/40 hover:bg-[#1c1f2c] px-3.5 py-1.5 font-semibold text-zinc-100 transition cursor-pointer shadow-xs"
            >
              <Settings className="w-3.5 h-3.5 text-sky-400" />
              Settings
            </button>
          </div>
        </div>
      </header>

      {/* Main 3-Column Dashboard */}
      <main className="relative z-10 max-w-[1520px] mx-auto px-5 sm:px-6 py-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left column: Repository input & parsed bug spec */}
        <section className="lg:col-span-3 space-y-4">
          <InputPanel
            demos={demos}
            repo={repo}
            issue={issue}
            isActive={state.isActive}
            activeProvider={activeProvider}
            activeModel={activeModel}
            apiKeyConfigured={apiKeyConfigured}
            onSelectDemo={handleSelectDemo}
            onRepoChange={setRepo}
            onIssueChange={setIssue}
            onRunLive={(opts) =>
              start({
                ...opts,
                provider: activeProvider,
                model: activeModel,
              })
            }
            onRunDemoReplay={startDemoReplay}
            onOpenSettings={() => setSettingsOpen(true)}
          />
          <IssueSummary summary={state.summary} />
        </section>

        {/* Center column: Phase state machine & live terminal trace */}
        <section className="lg:col-span-4 space-y-4">
          <PhaseTimeline
            current={state.current}
            attempt={state.attempt}
            done={state.done}
            failedPhase={state.failedPhase}
            lockedHash={state.lockedHash}
          />
          <LiveLog log={state.log} isActive={state.isActive} />
        </section>

        {/* Right column: Hero RED -> GREEN card, Tabbed Proof Artifacts & Proof Report */}
        <section className="lg:col-span-5 space-y-4">
          <StatusCard
            status={state.status}
            elapsedSec={state.elapsedSec}
            redOutput={state.redOutput}
            redReason={state.redReason}
            greenSummary={state.greenSummary}
            error={state.error}
            finalStatus={state.final?.status}
          />

          {hasArtifacts && (
            <div className="space-y-3">
              <div className="inline-flex rounded-xl border border-white/[0.08] bg-[#12131a] p-1 gap-1 text-xs">
                {state.diff && (
                  <button
                    type="button"
                    onClick={() => setArtifactTab("diff")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition cursor-pointer ${
                      artifactTab === "diff"
                        ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/35"
                        : "text-zinc-400 hover:text-zinc-200 border border-transparent"
                    }`}
                  >
                    <FileDiff className="w-3.5 h-3.5" />
                    Patch Diff
                  </button>
                )}
                {state.testCode && (
                  <button
                    type="button"
                    onClick={() => setArtifactTab("test")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition cursor-pointer ${
                      artifactTab === "test"
                        ? "bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/35"
                        : "text-zinc-400 hover:text-zinc-200 border border-transparent"
                    }`}
                  >
                    <FileCode2 className="w-3.5 h-3.5" />
                    Locked Test
                  </button>
                )}
                {state.redOutput && (
                  <button
                    type="button"
                    onClick={() => setArtifactTab("red")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition cursor-pointer ${
                      artifactTab === "red"
                        ? "bg-rose-500/15 text-rose-300 border border-rose-500/35"
                        : "text-zinc-400 hover:text-zinc-200 border border-transparent"
                    }`}
                  >
                    <Flame className="w-3.5 h-3.5" />
                    RED Output
                  </button>
                )}
              </div>

              {artifactTab === "diff" && state.diff && <DiffView diff={state.diff} />}
              {artifactTab === "test" && state.testCode && (
                <CodePanel
                  path={state.testPath}
                  code={state.testCode}
                  lockedHash={state.lockedHash}
                />
              )}
              {artifactTab === "red" && state.redOutput && (
                <div className="studio-panel rounded-2xl overflow-hidden">
                  <div className="px-4 py-2.5 border-b border-white/[0.06] bg-[#13141c] text-xs font-semibold text-rose-300 flex items-center gap-2">
                    <Flame className="w-3.5 h-3.5" />
                    Pytest RED Output (Before Fix)
                  </div>
                  <pre className="p-4 bg-[#0a0b10] font-mono text-[11.5px] leading-relaxed text-zinc-300 overflow-x-auto max-h-[340px] overflow-y-auto whitespace-pre-wrap">
                    {state.redOutput}
                  </pre>
                </div>
              )}
            </div>
          )}

          <ProofReport report={state.final} runId={state.runId} />
        </section>
      </main>

      <SettingsModal
        open={settingsOpen}
        settings={appSettings}
        onClose={() => setSettingsOpen(false)}
        onSaved={(updated) => setAppSettings(updated)}
      />
    </div>
  );
}
