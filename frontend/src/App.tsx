import { useEffect, useState } from "react";
import { Shield, Cpu, Box } from "lucide-react";
import { useRun } from "./useRun";
import { InputPanel, type DemoRepo } from "./components/InputPanel";
import { IssueSummary } from "./components/IssueSummary";
import { PhaseTimeline } from "./components/PhaseTimeline";
import { LiveLog } from "./components/LiveLog";
import { StatusCard } from "./components/StatusCard";
import { CodePanel } from "./components/CodePanel";
import { DiffView } from "./components/DiffView";
import { ProofReport } from "./components/ProofReport";

type Health = {
  status: string;
  sandbox_mode: string;
  docker_available: boolean;
  api_key_configured: boolean;
  model: string;
};

export default function App() {
  const { state, start, startDemoReplay } = useRun();
  const [demos, setDemos] = useState<DemoRepo[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [repo, setRepo] = useState("");
  const [issue, setIssue] = useState("");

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

    fetch("/api/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => {});
  }, []);

  const handleSelectDemo = (name: string) => {
    setRepo(name);
    const found = demos.find((d) => d.name === name);
    setIssue(found?.issue ?? "");
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* Header */}
      <header className="border-b border-zinc-800/80 bg-zinc-950/90 backdrop-blur sticky top-0 z-10">
        <div className="max-w-[1560px] mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-red-500 via-amber-500 to-emerald-500 flex items-center justify-center shadow-lg">
              <Shield className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-black tracking-tight flex items-center gap-2">
                ReproFirst
                <span className="text-[11px] font-mono font-medium uppercase tracking-wider px-2 py-0.5 rounded-full bg-zinc-800 text-zinc-300 border border-zinc-700">
                  RED → GREEN
                </span>
              </h1>
              <p className="text-xs text-zinc-400">
                Don&apos;t trust the AI patch. Watch the test go red, then green.
              </p>
            </div>
          </div>

          {health && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1 text-zinc-300 font-mono">
                <Cpu className="w-3.5 h-3.5 text-sky-400" />
                {health.model}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1 text-zinc-300 font-mono">
                <Box className="w-3.5 h-3.5 text-emerald-400" />
                sandbox: {state.sandboxBackend || (health.docker_available ? "docker" : "local")}
              </span>
            </div>
          )}
        </div>
      </header>

      {/* Main 3-Column Dashboard */}
      <main className="max-w-[1560px] mx-auto px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left column: Input & parsed issue spec */}
        <section className="lg:col-span-3 space-y-4">
          <InputPanel
            demos={demos}
            repo={repo}
            issue={issue}
            isActive={state.isActive}
            apiKeyConfigured={health?.api_key_configured ?? true}
            onSelectDemo={handleSelectDemo}
            onRepoChange={setRepo}
            onIssueChange={setIssue}
            onRunLive={start}
            onRunDemoReplay={startDemoReplay}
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
          <LiveLog log={state.log} />
        </section>

        {/* Right column: Hero RED -> GREEN card, locked test, patch diff & Proof Report */}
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
          <CodePanel
            path={state.testPath}
            code={state.testCode}
            lockedHash={state.lockedHash}
          />
          <DiffView diff={state.diff} />
          <ProofReport report={state.final} runId={state.runId} />
        </section>
      </main>
    </div>
  );
}
