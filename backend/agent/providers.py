"""Multi-provider LLM adapter supporting Anthropic Claude, Google Gemini, and DeepSeek.

All three providers implement native multi-turn tool calling with a single unified
conversation interface consumed by `backend.agent.loop.run_phase`.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any

import anthropic
import httpx

from backend.config import settings

SUPPORTED_PROVIDERS = ("anthropic", "gemini", "deepseek")


PROVIDER_CATALOG: dict[str, dict[str, Any]] = {
    "anthropic": {
        "id": "anthropic",
        "label": "Anthropic Claude",
        "env_var": "ANTHROPIC_API_KEY",
        "default_model": "claude-sonnet-4-5-20250929",
        "models": [
            {"id": "claude-sonnet-4-5-20250929", "label": "Claude Sonnet 4.5", "in_mtok": 3.0, "out_mtok": 15.0},
            {"id": "claude-sonnet-4-20250514", "label": "Claude Sonnet 4", "in_mtok": 3.0, "out_mtok": 15.0},
            {"id": "claude-3-7-sonnet-latest", "label": "Claude 3.7 Sonnet", "in_mtok": 3.0, "out_mtok": 15.0},
            {"id": "claude-3-5-haiku-latest", "label": "Claude 3.5 Haiku", "in_mtok": 0.8, "out_mtok": 4.0},
        ],
    },
    "gemini": {
        "id": "gemini",
        "label": "Google Gemini",
        "env_var": "GEMINI_API_KEY",
        "default_model": "gemini-2.5-flash",
        "models": [
            {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash", "in_mtok": 0.15, "out_mtok": 0.60},
            {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro", "in_mtok": 1.25, "out_mtok": 10.0},
            {"id": "gemini-2.0-flash", "label": "Gemini 2.0 Flash", "in_mtok": 0.10, "out_mtok": 0.40},
        ],
    },
    "deepseek": {
        "id": "deepseek",
        "label": "DeepSeek",
        "env_var": "DEEPSEEK_API_KEY",
        "default_model": "DeepSeek-V4.1-Flash-1017",
        "models": [
            {"id": "DeepSeek-V4.1-Flash-1017", "label": "DeepSeek V4.1 Flash (1017)", "in_mtok": 0.14, "out_mtok": 0.28},
            {"id": "deepseek-chat", "label": "DeepSeek Chat (V3)", "in_mtok": 0.27, "out_mtok": 1.10},
            {"id": "deepseek-reasoner", "label": "DeepSeek Reasoner (R1)", "in_mtok": 0.55, "out_mtok": 2.19},
        ],
    },
}


def is_key_set(value: str | None) -> bool:
    if not value:
        return False
    stripped = value.strip()
    if not stripped:
        return False
    placeholders = ("your-key", "sk-ant-...", "sk-...", "AIza...", "your_")
    return not any(p in stripped for p in placeholders)


def mask_key(value: str | None) -> str:
    if not is_key_set(value):
        return ""
    s = (value or "").strip()
    if len(s) <= 8:
        return "•" * len(s)
    return f"{s[:4]}••••{s[-4:]}"


def get_api_key(provider: str) -> str:
    p = provider.lower()
    if p == "anthropic":
        return settings.anthropic_api_key
    if p == "gemini":
        return settings.gemini_api_key
    if p == "deepseek":
        return settings.deepseek_api_key
    raise ValueError(f"Unsupported provider: {provider}")


def get_model_pricing(provider: str, model: str) -> tuple[float, float]:
    info = PROVIDER_CATALOG.get(provider.lower())
    if info:
        for m in info["models"]:
            if m["id"] == model:
                return float(m["in_mtok"]), float(m["out_mtok"])
    return settings.input_cost_per_mtok, settings.output_cost_per_mtok


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolOutcome:
    tool_call_id: str
    name: str
    content: str
    is_error: bool = False


@dataclass
class LLMResponse:
    texts: list[str] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    stop_reason: str = "end_turn"


class BaseConversation:
    """Provider-specific conversation driver with a unified turn interface."""

    def __init__(self, model: str, system: str, tools: list[dict[str, Any]], user_msg: str) -> None:
        self.model = model
        self.system = system
        self.tools = tools
        self.user_msg = user_msg

    def step(self) -> LLMResponse:
        raise NotImplementedError

    def add_tool_results(self, outcomes: list[ToolOutcome]) -> None:
        raise NotImplementedError

    def add_user_nudge(self, text: str) -> None:
        raise NotImplementedError


class AnthropicConversation(BaseConversation):
    def __init__(
        self,
        model: str,
        system: str,
        tools: list[dict[str, Any]],
        user_msg: str,
        api_key: str,
        client: Any | None = None,
    ) -> None:
        super().__init__(model, system, tools, user_msg)
        self.client = client or anthropic.Anthropic(api_key=api_key)
        self.messages: list[dict[str, Any]] = [{"role": "user", "content": user_msg}]

    def step(self) -> LLMResponse:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=self.system,
            tools=self.tools,
            messages=self.messages,
        )
        self.messages.append({"role": "assistant", "content": resp.content})

        texts: list[str] = []
        calls: list[ToolCall] = []
        for block in resp.content:
            if block.type == "text" and block.text.strip():
                texts.append(block.text)
            elif block.type == "tool_use":
                calls.append(ToolCall(id=block.id, name=block.name, input=dict(block.input)))

        return LLMResponse(
            texts=texts,
            tool_calls=calls,
            input_tokens=int(getattr(resp.usage, "input_tokens", 0) or 0),
            output_tokens=int(getattr(resp.usage, "output_tokens", 0) or 0),
            stop_reason=str(getattr(resp, "stop_reason", "end_turn") or "end_turn"),
        )

    def add_tool_results(self, outcomes: list[ToolOutcome]) -> None:
        payload = []
        for o in outcomes:
            entry: dict[str, Any] = {
                "type": "tool_result",
                "tool_use_id": o.tool_call_id,
                "content": o.content,
            }
            if o.is_error:
                entry["is_error"] = True
            payload.append(entry)
        self.messages.append({"role": "user", "content": payload})

    def add_user_nudge(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})


class DeepSeekConversation(BaseConversation):
    """DeepSeek OpenAI-compatible Chat Completions tool-use driver."""

    def __init__(
        self,
        model: str,
        system: str,
        tools: list[dict[str, Any]],
        user_msg: str,
        api_key: str,
        base_url: str | None = None,
    ) -> None:
        super().__init__(model, system, tools, user_msg)
        self.api_key = api_key
        self.base_url = (base_url or settings.deepseek_base_url).rstrip("/")
        self.oai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t["input_schema"],
                },
            }
            for t in tools
        ]
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_msg},
        ]

    def step(self) -> LLMResponse:
        resp = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": self.messages,
                "tools": self.oai_tools,
                "tool_choice": "auto",
                "max_tokens": 4096,
            },
            timeout=120,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"DeepSeek API error ({resp.status_code}): {resp.text[:500]}")

        data = resp.json()
        choice = data["choices"][0]
        msg = choice["message"]

        assistant_record: dict[str, Any] = {
            "role": "assistant",
            "content": msg.get("content") or "",
        }
        if msg.get("reasoning_content") is not None:
            assistant_record["reasoning_content"] = msg["reasoning_content"]
        if msg.get("tool_calls"):
            assistant_record["tool_calls"] = msg["tool_calls"]
        self.messages.append(assistant_record)

        texts: list[str] = []
        if msg.get("content") and str(msg["content"]).strip():
            texts.append(str(msg["content"]))
        elif msg.get("reasoning_content") and str(msg["reasoning_content"]).strip():
            texts.append(str(msg["reasoning_content"]))

        calls: list[ToolCall] = []
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                parsed_args = {}
            calls.append(
                ToolCall(
                    id=str(tc.get("id") or f"ds_tc_{idx}"),
                    name=str(fn.get("name") or ""),
                    input=parsed_args if isinstance(parsed_args, dict) else {},
                )
            )

        usage = data.get("usage") or {}
        finish_reason = choice.get("finish_reason") or "stop"
        stop_reason = "tool_use" if calls else ("end_turn" if finish_reason == "stop" else finish_reason)

        return LLMResponse(
            texts=texts,
            tool_calls=calls,
            input_tokens=int(usage.get("prompt_tokens", 0) or 0),
            output_tokens=int(usage.get("completion_tokens", 0) or 0),
            stop_reason=stop_reason,
        )

    def add_tool_results(self, outcomes: list[ToolOutcome]) -> None:
        for o in outcomes:
            self.messages.append(
                {
                    "role": "tool",
                    "tool_call_id": o.tool_call_id,
                    "content": o.content,
                }
            )

    def add_user_nudge(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})


def _clean_gemini_schema(schema: Any) -> Any:
    """Recursively remove JSON Schema keys unsupported by Gemini functionDeclarations."""
    if isinstance(schema, dict):
        return {
            k: _clean_gemini_schema(v)
            for k, v in schema.items()
            if k not in ("additionalProperties", "$schema", "default")
        }
    if isinstance(schema, list):
        return [_clean_gemini_schema(item) for item in schema]
    return schema


class GeminiConversation(BaseConversation):
    """Google Gemini REST API native tool-use driver (preserves thoughtSignature parts)."""

    def __init__(
        self,
        model: str,
        system: str,
        tools: list[dict[str, Any]],
        user_msg: str,
        api_key: str,
        base_url: str | None = None,
    ) -> None:
        super().__init__(model, system, tools, user_msg)
        self.api_key = api_key
        self.base_url = (base_url or settings.gemini_base_url).rstrip("/")
        self._turn = 0
        self.declarations = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": _clean_gemini_schema(t["input_schema"]),
            }
            for t in tools
        ]
        self.contents: list[dict[str, Any]] = [
            {"role": "user", "parts": [{"text": user_msg}]}
        ]

    def step(self) -> LLMResponse:
        self._turn += 1
        resp = httpx.post(
            f"{self.base_url}/models/{self.model}:generateContent",
            headers={
                "x-goog-api-key": self.api_key,
                "Content-Type": "application/json",
            },
            json={
                "systemInstruction": {"parts": [{"text": self.system}]},
                "contents": self.contents,
                "tools": [{"functionDeclarations": self.declarations}],
                "generationConfig": {"maxOutputTokens": 4096},
            },
            timeout=120,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Google Gemini API error ({resp.status_code}): {resp.text[:500]}")

        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Gemini returned no candidates: {json.dumps(data)[:400]}")

        cand = candidates[0]
        content = cand.get("content") or {"role": "model", "parts": []}
        parts = content.get("parts") or []
        # Append verbatim model content so thoughtSignature / thought parts remain intact
        self.contents.append({"role": "model", "parts": parts})

        texts: list[str] = []
        calls: list[ToolCall] = []
        for idx, part in enumerate(parts):
            if "text" in part and not part.get("thought") and str(part["text"]).strip():
                texts.append(str(part["text"]))
            if "functionCall" in part:
                fc = part["functionCall"]
                calls.append(
                    ToolCall(
                        id=f"gemini_tc_{self._turn}_{idx}",
                        name=str(fc.get("name") or ""),
                        input=dict(fc.get("args") or {}),
                    )
                )

        usage = data.get("usageMetadata") or {}
        in_tok = int(usage.get("promptTokenCount", 0) or 0)
        out_tok = int(usage.get("candidatesTokenCount", 0) or 0) + int(
            usage.get("thoughtsTokenCount", 0) or 0
        )

        return LLMResponse(
            texts=texts,
            tool_calls=calls,
            input_tokens=in_tok,
            output_tokens=out_tok,
            stop_reason="tool_use" if calls else "end_turn",
        )

    def add_tool_results(self, outcomes: list[ToolOutcome]) -> None:
        parts = [
            {
                "functionResponse": {
                    "name": o.name,
                    "response": {
                        "result": o.content,
                        "is_error": o.is_error,
                    },
                }
            }
            for o in outcomes
        ]
        self.contents.append({"role": "user", "parts": parts})

    def add_user_nudge(self, text: str) -> None:
        self.contents.append({"role": "user", "parts": [{"text": text}]})


def create_conversation(
    provider: str,
    model: str,
    system: str,
    tools: list[dict[str, Any]],
    user_msg: str,
    client: Any | None = None,
) -> BaseConversation:
    p = provider.lower()
    if p not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported provider '{provider}'. Choose from: {', '.join(SUPPORTED_PROVIDERS)}")

    api_key = get_api_key(p)
    if client is None and not is_key_set(api_key):
        env_var = PROVIDER_CATALOG[p]["env_var"]
        label = PROVIDER_CATALOG[p]["label"]
        raise RuntimeError(
            f"{label} API key ({env_var}) is not configured. Open Settings in the dashboard or add {env_var} to .env."
        )

    if p == "anthropic":
        return AnthropicConversation(model, system, tools, user_msg, api_key=api_key, client=client)
    if p == "deepseek":
        return DeepSeekConversation(model, system, tools, user_msg, api_key=api_key)
    if p == "gemini":
        return GeminiConversation(model, system, tools, user_msg, api_key=api_key)
    raise ValueError(f"Unsupported provider: {provider}")


def test_provider_connection(
    provider: str,
    model: str | None = None,
    api_key_override: str | None = None,
) -> dict[str, Any]:
    """Send a minimal ping request to validate provider credentials and model access."""
    p = provider.lower()
    if p not in SUPPORTED_PROVIDERS:
        return {"ok": False, "latency_ms": 0, "message": f"Unsupported provider: {provider}"}

    target_model = (model or PROVIDER_CATALOG[p]["default_model"]).strip()
    api_key = (api_key_override or get_api_key(p) or "").strip()
    if not is_key_set(api_key):
        env_var = PROVIDER_CATALOG[p]["env_var"]
        return {"ok": False, "latency_ms": 0, "message": f"{env_var} is missing"}

    t0 = time.perf_counter()
    try:
        if p == "anthropic":
            cli = anthropic.Anthropic(api_key=api_key)
            cli.messages.create(
                model=target_model,
                max_tokens=8,
                messages=[{"role": "user", "content": "Reply with OK"}],
            )
        elif p == "deepseek":
            r = httpx.post(
                f"{settings.deepseek_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": target_model,
                    "messages": [{"role": "user", "content": "Reply with OK"}],
                    "max_tokens": 8,
                },
                timeout=30,
            )
            if r.status_code >= 400:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        elif p == "gemini":
            r = httpx.post(
                f"{settings.gemini_base_url.rstrip('/')}/models/{target_model}:generateContent",
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json={
                    "contents": [{"role": "user", "parts": [{"text": "Reply with OK"}]}],
                    "generationConfig": {"maxOutputTokens": 8},
                },
                timeout=30,
            )
            if r.status_code >= 400:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "ok": True,
            "latency_ms": elapsed_ms,
            "message": f"Connected to {PROVIDER_CATALOG[p]['label']} ({target_model}) in {elapsed_ms} ms",
        }
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return {"ok": False, "latency_ms": elapsed_ms, "message": str(exc)[:300]}
