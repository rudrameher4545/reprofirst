import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  X,
  CheckCircle2,
  AlertCircle,
  Eye,
  EyeOff,
  Loader2,
  PlugZap,
  Save,
  KeyRound,
  Cpu,
  Sliders,
} from "lucide-react";

export type ProviderId = "anthropic" | "gemini" | "deepseek";

export type ModelOption = {
  id: string;
  label: string;
  in_mtok: number;
  out_mtok: number;
};

export type ProviderInfo = {
  id: ProviderId;
  label: string;
  env_var: string;
  default_model: string;
  configured: boolean;
  masked_key: string;
  models: ModelOption[];
};

export type AppSettings = {
  provider: ProviderId;
  model: string;
  sandbox_mode: "auto" | "docker" | "local";
  max_tokens_per_run: number;
  deepseek_base_url: string;
  github_token_configured: boolean;
  github_token_masked: string;
  docker_available: boolean;
  providers: ProviderInfo[];
};

type Props = {
  open: boolean;
  settings: AppSettings | null;
  onClose: () => void;
  onSaved: (updated: AppSettings) => void;
};

const PROVIDER_ACCENT: Record<ProviderId, string> = {
  anthropic: "text-amber-300 border-amber-500/40 bg-amber-500/10",
  gemini: "text-sky-300 border-sky-500/40 bg-sky-500/10",
  deepseek: "text-indigo-300 border-indigo-500/40 bg-indigo-500/10",
};

export function SettingsModal({ open, settings, onClose, onSaved }: Props) {
  const [provider, setProvider] = useState<ProviderId>("anthropic");
  const [model, setModel] = useState("");
  const [sandboxMode, setSandboxMode] = useState<"auto" | "docker" | "local">("auto");
  const [maxTokens, setMaxTokens] = useState(400000);
  const [deepseekBaseUrl, setDeepseekBaseUrl] = useState("https://api.deepseek.com");
  const [persistEnv, setPersistEnv] = useState(true);

  const [anthropicKey, setAnthropicKey] = useState("");
  const [geminiKey, setGeminiKey] = useState("");
  const [deepseekKey, setDeepseekKey] = useState("");
  const [githubToken, setGithubToken] = useState("");
  const [showKeys, setShowKeys] = useState<Record<string, boolean>>({});

  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [saveFeedback, setSaveFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    if (!open || !settings) return;
    setProvider(settings.provider);
    setModel(settings.model);
    setSandboxMode(settings.sandbox_mode);
    setMaxTokens(settings.max_tokens_per_run);
    setDeepseekBaseUrl(settings.deepseek_base_url);
    setAnthropicKey("");
    setGeminiKey("");
    setDeepseekKey("");
    setGithubToken("");
    setSaveFeedback(null);
    setTestResult(null);
  }, [open, settings]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const activeProviderMeta = settings?.providers.find((p) => p.id === provider);

  const handleSelectProvider = (next: ProviderId) => {
    setProvider(next);
    setTestResult(null);
    const meta = settings?.providers.find((p) => p.id === next);
    if (meta) {
      setModel(meta.default_model);
    }
  };

  const getDraftKeyFor = (pid: ProviderId) => {
    if (pid === "anthropic") return anthropicKey.trim();
    if (pid === "gemini") return geminiKey.trim();
    return deepseekKey.trim();
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const draftKey = getDraftKeyFor(provider);
      const res = await fetch("/api/settings/test", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          provider,
          model: model.trim() || undefined,
          api_key: draftKey || undefined,
        }),
      });
      const data = await res.json();
      setTestResult({ ok: Boolean(data.ok), message: data.message || "Done" });
    } catch (err: any) {
      setTestResult({ ok: false, message: err?.message || "Connection test failed" });
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setSaveFeedback(null);
    try {
      const payload: Record<string, any> = {
        provider,
        model: model.trim() || activeProviderMeta?.default_model,
        sandbox_mode: sandboxMode,
        max_tokens_per_run: Number(maxTokens) || 400000,
        deepseek_base_url: deepseekBaseUrl.trim() || "https://api.deepseek.com",
        persist_to_env: persistEnv,
      };
      if (anthropicKey.trim()) payload.anthropic_api_key = anthropicKey.trim();
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (deepseekKey.trim()) payload.deepseek_api_key = deepseekKey.trim();
      if (githubToken.trim()) payload.github_token = githubToken.trim();

      const res = await fetch("/api/settings", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || "Failed to save settings");
      }
      const updated: AppSettings = await res.json();
      onSaved(updated);
      setAnthropicKey("");
      setGeminiKey("");
      setDeepseekKey("");
      setGithubToken("");
      setSaveFeedback({
        ok: true,
        text: persistEnv ? "Settings saved and persisted to .env" : "Settings applied for this session",
      });
    } catch (err: any) {
      setSaveFeedback({ ok: false, text: err?.message || "Save failed" });
    } finally {
      setSaving(false);
    }
  };

  const renderKeyInput = (
    id: string,
    label: string,
    envVar: string,
    placeholder: string,
    value: string,
    onChange: (v: string) => void,
    configured: boolean,
    masked: string
  ) => {
    const visible = Boolean(showKeys[id]);
    return (
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <label htmlFor={`key-${id}`} className="text-xs font-medium text-zinc-200">
            {label}{" "}
            <span className="font-mono text-[11px] text-zinc-500">({envVar})</span>
          </label>
          {configured ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 text-[11px] font-mono text-emerald-300">
              <CheckCircle2 className="w-3 h-3" />
              {masked || "Set"}
            </span>
          ) : (
            <span className="text-[11px] text-zinc-500">Not set</span>
          )}
        </div>
        <div className="relative">
          <input
            id={`key-${id}`}
            type={visible ? "text" : "password"}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder={configured ? "Enter new key to replace existing…" : placeholder}
            autoComplete="off"
            className="w-full rounded-xl border border-zinc-800 bg-[#09090b] pl-3 pr-10 py-2 text-xs font-mono text-zinc-100 placeholder:text-zinc-600 focus:border-sky-500/70 focus:outline-none transition"
          />
          <button
            type="button"
            onClick={() => setShowKeys((p) => ({ ...p, [id]: !p[id] }))}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-200 cursor-pointer"
            aria-label={visible ? "Hide key" : "Show key"}
          >
            {visible ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>
    );
  };

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/70 backdrop-blur-xs"
          />

          {/* Slide-over drawer */}
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 32, stiffness: 360 }}
            className="relative z-10 w-full max-w-lg h-full bg-[#111114] border-l border-zinc-800 flex flex-col shadow-2xl"
          >
            {/* Drawer Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-zinc-800/90">
              <div className="flex items-center gap-2.5">
                <Sliders className="w-4 h-4 text-sky-400" />
                <h2 className="text-base font-bold tracking-tight text-zinc-100">
                  AI Provider &amp; Runtime Settings
                </h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg p-1.5 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition cursor-pointer"
                aria-label="Close settings"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Scrollable Body */}
            <div className="flex-1 overflow-y-auto px-6 py-5 space-y-6">
              {/* 1. Provider Selection */}
              <div className="space-y-2.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-zinc-300">
                  <Cpu className="w-3.5 h-3.5 text-zinc-400" />
                  AI Provider
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {(settings?.providers || []).map((p) => {
                    const selected = p.id === provider;
                    return (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => handleSelectProvider(p.id)}
                        className={`rounded-xl border p-3 text-left transition cursor-pointer ${
                          selected
                            ? PROVIDER_ACCENT[p.id]
                            : "border-zinc-800 bg-[#09090b] text-zinc-300 hover:border-zinc-700"
                        }`}
                      >
                        <div className="text-xs font-semibold leading-tight">
                          {p.label.replace("Anthropic ", "").replace("Google ", "")}
                        </div>
                        <div className="mt-1.5 flex items-center gap-1.5 text-[11px]">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              p.configured || getDraftKeyFor(p.id)
                                ? "bg-emerald-400"
                                : "bg-zinc-600"
                            }`}
                          />
                          <span className="opacity-80">
                            {p.configured || getDraftKeyFor(p.id) ? "Ready" : "No key"}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* 2. Model Selection */}
              <div className="space-y-2.5">
                <label className="text-xs font-semibold text-zinc-300 block">
                  Model ({activeProviderMeta?.label || provider})
                </label>

                {activeProviderMeta && (
                  <div className="grid grid-cols-1 gap-1.5">
                    {activeProviderMeta.models.map((m) => {
                      const active = model === m.id;
                      return (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => setModel(m.id)}
                          className={`flex items-center justify-between rounded-xl border px-3 py-2 text-left transition cursor-pointer ${
                            active
                              ? "border-sky-500/60 bg-sky-500/10 text-zinc-100"
                              : "border-zinc-800/80 bg-[#09090b] text-zinc-300 hover:border-zinc-700"
                          }`}
                        >
                          <div>
                            <div className="text-xs font-semibold">{m.label}</div>
                            <div className="text-[11px] font-mono text-zinc-500">{m.id}</div>
                          </div>
                          <div className="text-[11px] font-mono tabular-nums text-zinc-400">
                            ${m.in_mtok}/${m.out_mtok} /1M
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}

                <input
                  type="text"
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  placeholder="Or type any custom model ID…"
                  className="w-full rounded-xl border border-zinc-800 bg-[#09090b] px-3 py-2 text-xs font-mono text-zinc-100 placeholder:text-zinc-600 focus:border-sky-500/70 focus:outline-none"
                />
              </div>

              {/* 3. API Keys */}
              <div className="space-y-3.5 pt-2 border-t border-zinc-800/80">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-semibold text-zinc-300">
                    <KeyRound className="w-3.5 h-3.5 text-zinc-400" />
                    API Keys
                  </div>
                  <button
                    type="button"
                    disabled={testing}
                    onClick={handleTest}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 hover:bg-zinc-800 px-2.5 py-1 text-[11px] font-medium text-zinc-200 transition disabled:opacity-50 cursor-pointer"
                  >
                    {testing ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <PlugZap className="w-3 h-3 text-sky-400" />
                    )}
                    Test {activeProviderMeta?.label.split(" ").pop()}
                  </button>
                </div>

                {testResult && (
                  <div
                    className={`rounded-xl border px-3 py-2 text-xs flex items-start gap-2 ${
                      testResult.ok
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                        : "border-red-500/30 bg-red-500/10 text-red-200"
                    }`}
                  >
                    {testResult.ok ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    ) : (
                      <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                    )}
                    <span className="break-words">{testResult.message}</span>
                  </div>
                )}

                {settings && (
                  <div className="space-y-3">
                    {renderKeyInput(
                      "anthropic",
                      "Anthropic Claude",
                      "ANTHROPIC_API_KEY",
                      "sk-ant-...",
                      anthropicKey,
                      setAnthropicKey,
                      settings.providers.find((p) => p.id === "anthropic")?.configured ?? false,
                      settings.providers.find((p) => p.id === "anthropic")?.masked_key ?? ""
                    )}
                    {renderKeyInput(
                      "gemini",
                      "Google Gemini",
                      "GEMINI_API_KEY",
                      "AIza...",
                      geminiKey,
                      setGeminiKey,
                      settings.providers.find((p) => p.id === "gemini")?.configured ?? false,
                      settings.providers.find((p) => p.id === "gemini")?.masked_key ?? ""
                    )}
                    {renderKeyInput(
                      "deepseek",
                      "DeepSeek",
                      "DEEPSEEK_API_KEY",
                      "sk-...",
                      deepseekKey,
                      setDeepseekKey,
                      settings.providers.find((p) => p.id === "deepseek")?.configured ?? false,
                      settings.providers.find((p) => p.id === "deepseek")?.masked_key ?? ""
                    )}
                    {provider === "deepseek" && (
                      <div className="space-y-1">
                        <label className="text-[11px] font-medium text-zinc-400">
                          DeepSeek Base URL
                        </label>
                        <input
                          type="text"
                          value={deepseekBaseUrl}
                          onChange={(e) => setDeepseekBaseUrl(e.target.value)}
                          className="w-full rounded-xl border border-zinc-800 bg-[#09090b] px-3 py-1.5 text-xs font-mono text-zinc-200 focus:border-sky-500/70 focus:outline-none"
                        />
                      </div>
                    )}
                    {renderKeyInput(
                      "github",
                      "GitHub Token (Optional)",
                      "GITHUB_TOKEN",
                      "ghp_...",
                      githubToken,
                      setGithubToken,
                      settings.github_token_configured,
                      settings.github_token_masked
                    )}
                  </div>
                )}
              </div>

              {/* 4. Sandbox & Budget */}
              <div className="space-y-3 pt-2 border-t border-zinc-800/80">
                <div className="text-xs font-semibold text-zinc-300">Sandbox &amp; Budget</div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label className="text-[11px] text-zinc-400 block">Sandbox Mode</label>
                    <div className="grid grid-cols-3 rounded-xl border border-zinc-800 bg-[#09090b] p-0.5 text-[11px]">
                      {(["auto", "docker", "local"] as const).map((m) => (
                        <button
                          key={m}
                          type="button"
                          onClick={() => setSandboxMode(m)}
                          className={`rounded-lg py-1.5 font-medium capitalize transition cursor-pointer ${
                            sandboxMode === m
                              ? "bg-zinc-800 text-zinc-100"
                              : "text-zinc-500 hover:text-zinc-300"
                          }`}
                        >
                          {m}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-[11px] text-zinc-400 block">Max Tokens / Run</label>
                    <input
                      type="number"
                      min={10000}
                      max={5000000}
                      step={50000}
                      value={maxTokens}
                      onChange={(e) => setMaxTokens(Number(e.target.value))}
                      className="w-full rounded-xl border border-zinc-800 bg-[#09090b] px-3 py-1.5 text-xs font-mono tabular-nums text-zinc-100 focus:border-sky-500/70 focus:outline-none"
                    />
                  </div>
                </div>

                <label className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer pt-1">
                  <input
                    type="checkbox"
                    checked={persistEnv}
                    onChange={(e) => setPersistEnv(e.target.checked)}
                    className="rounded border-zinc-700 bg-zinc-900 accent-sky-500"
                  />
                  Persist configuration to local <code className="text-zinc-400">.env</code> file
                </label>
              </div>

              {saveFeedback && (
                <div
                  className={`rounded-xl border px-3 py-2 text-xs flex items-center gap-2 ${
                    saveFeedback.ok
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                      : "border-red-500/30 bg-red-500/10 text-red-200"
                  }`}
                >
                  {saveFeedback.ok ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  ) : (
                    <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />
                  )}
                  {saveFeedback.text}
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-4 border-t border-zinc-800/90 flex items-center justify-end gap-2.5 bg-[#0d0d10]">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-zinc-800 bg-zinc-900 hover:bg-zinc-800 px-4 py-2 text-xs font-medium text-zinc-300 transition cursor-pointer"
              >
                Close
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                className="inline-flex items-center gap-2 rounded-xl bg-sky-500 hover:bg-sky-400 px-4 py-2 text-xs font-semibold text-zinc-950 transition disabled:opacity-50 cursor-pointer"
              >
                {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                Save Settings
              </button>
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
