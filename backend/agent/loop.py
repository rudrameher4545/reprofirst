from typing import Any

import anthropic

from backend.agent.tools import PHASE_TOOLS, SCHEMAS, TOOL_FUNCS, ToolContext, ToolError
from backend.config import settings
from backend.events import EventBus


class Budget:
    """Tracks token usage and estimated USD cost across all phases of a run."""

    def __init__(self) -> None:
        self.input: int = 0
        self.output: int = 0

    @property
    def total(self) -> int:
        return self.input + self.output

    @property
    def cost_usd(self) -> float:
        in_cost = (self.input / 1_000_000) * settings.input_cost_per_mtok
        out_cost = (self.output / 1_000_000) * settings.output_cost_per_mtok
        return round(in_cost + out_cost, 4)


def _get_client() -> anthropic.Anthropic:
    if not settings.anthropic_api_key or settings.anthropic_api_key.startswith("sk-ant-your"):
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not configured. Copy .env.example to .env and add your Anthropic API key."
        )
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def run_phase(
    ctx: ToolContext,
    bus: EventBus,
    budget: Budget,
    system: str,
    user_msg: str,
    submit_schema: dict[str, Any],
    max_turns: int = 25,
    client: Any | None = None,
) -> dict[str, Any]:
    api_client = client or _get_client()
    tools = [{"name": n, **SCHEMAS[n]} for n in PHASE_TOOLS.get(ctx.phase, [])]
    tools.append(
        {
            "name": "submit",
            "description": "Submit the structured final result of this phase.",
            "input_schema": submit_schema,
        }
    )
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_msg}]
    ctx.submitted = None

    for _ in range(max_turns):
        if budget.total > settings.max_tokens_per_run:
            raise RuntimeError(f"Token budget exceeded ({budget.total} > {settings.max_tokens_per_run})")

        resp = api_client.messages.create(
            model=settings.reprofirst_model,
            max_tokens=4096,
            system=system,
            tools=tools,
            messages=messages,
        )
        budget.input += resp.usage.input_tokens
        budget.output += resp.usage.output_tokens
        messages.append({"role": "assistant", "content": resp.content})

        results: list[dict[str, Any]] = []
        for block in resp.content:
            if block.type == "text" and block.text.strip():
                bus.emit("agent_thought", phase=ctx.phase, text=block.text[:400])
            if block.type != "tool_use":
                continue

            safe_args = {
                k: (v[:200] if isinstance(v, str) else v)
                for k, v in block.input.items()
            }
            bus.emit("tool_call", phase=ctx.phase, tool=block.name, args=safe_args)

            try:
                fn = TOOL_FUNCS.get(block.name)
                if fn is None:
                    raise ToolError(f"Unknown tool: {block.name}")
                if block.name != "submit" and block.name not in PHASE_TOOLS.get(ctx.phase, []):
                    raise ToolError(f"Tool '{block.name}' is not permitted in phase {ctx.phase}")

                out = fn(ctx, **block.input)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(out)[:12000],
                    }
                )
                if block.name == "run_tests":
                    bus.emit("test_result", phase=ctx.phase, raw=out)
                if block.name == "write_test_file":
                    bus.emit(
                        "file_written",
                        path=block.input["path"],
                        content=block.input["content"],
                    )
            except (ToolError, Exception) as exc:
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"ERROR: {exc}",
                        "is_error": True,
                    }
                )

        if ctx.submitted is not None:
            return ctx.submitted
        if resp.stop_reason == "end_turn" and not results:
            messages.append(
                {
                    "role": "user",
                    "content": "Please call the `submit` tool now to complete this phase.",
                }
            )
            continue
        messages.append({"role": "user", "content": results})

    raise RuntimeError(f"{ctx.phase}: failed to call `submit` within {max_turns} turns")
