from typing import Any

from backend.agent.providers import (
    ToolOutcome,
    create_conversation,
    get_model_pricing,
)
from backend.agent.tools import PHASE_TOOLS, SCHEMAS, TOOL_FUNCS, ToolContext, ToolError
from backend.config import settings
from backend.events import EventBus


class Budget:
    """Tracks token usage and estimated USD cost across all phases of a run."""

    def __init__(self, provider: str | None = None, model: str | None = None) -> None:
        self.provider = (provider or settings.reprofirst_provider).lower()
        self.model = model or settings.reprofirst_model
        self.input: int = 0
        self.output: int = 0

    @property
    def total(self) -> int:
        return self.input + self.output

    @property
    def cost_usd(self) -> float:
        in_mtok, out_mtok = get_model_pricing(self.provider, self.model)
        in_cost = (self.input / 1_000_000) * in_mtok
        out_cost = (self.output / 1_000_000) * out_mtok
        return round(in_cost + out_cost, 4)


def run_phase(
    ctx: ToolContext,
    bus: EventBus,
    budget: Budget,
    system: str,
    user_msg: str,
    submit_schema: dict[str, Any],
    max_turns: int = 25,
    client: Any | None = None,
    provider: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    active_provider = (provider or budget.provider or settings.reprofirst_provider).lower()
    active_model = model or budget.model or settings.reprofirst_model

    tools = [{"name": n, **SCHEMAS[n]} for n in PHASE_TOOLS.get(ctx.phase, [])]
    tools.append(
        {
            "name": "submit",
            "description": "Submit the structured final result of this phase.",
            "input_schema": submit_schema,
        }
    )

    convo = create_conversation(
        provider=active_provider,
        model=active_model,
        system=system,
        tools=tools,
        user_msg=user_msg,
        client=client,
    )
    ctx.submitted = None

    for _ in range(max_turns):
        if budget.total > settings.max_tokens_per_run:
            raise RuntimeError(f"Token budget exceeded ({budget.total} > {settings.max_tokens_per_run})")

        resp = convo.step()
        budget.input += resp.input_tokens
        budget.output += resp.output_tokens

        for text in resp.texts:
            if text.strip():
                bus.emit("agent_thought", phase=ctx.phase, text=text[:400])

        outcomes: list[ToolOutcome] = []
        for tc in resp.tool_calls:
            safe_args = {
                k: (v[:200] if isinstance(v, str) else v)
                for k, v in tc.input.items()
            }
            bus.emit("tool_call", phase=ctx.phase, tool=tc.name, args=safe_args)

            try:
                fn = TOOL_FUNCS.get(tc.name)
                if fn is None:
                    raise ToolError(f"Unknown tool: {tc.name}")
                if tc.name != "submit" and tc.name not in PHASE_TOOLS.get(ctx.phase, []):
                    raise ToolError(f"Tool '{tc.name}' is not permitted in phase {ctx.phase}")

                out = fn(ctx, **tc.input)
                outcomes.append(
                    ToolOutcome(
                        tool_call_id=tc.id,
                        name=tc.name,
                        content=str(out)[:12000],
                        is_error=False,
                    )
                )
                if tc.name == "run_tests":
                    bus.emit("test_result", phase=ctx.phase, raw=out)
                if tc.name == "write_test_file":
                    bus.emit(
                        "file_written",
                        path=tc.input["path"],
                        content=tc.input["content"],
                    )
            except (ToolError, Exception) as exc:
                outcomes.append(
                    ToolOutcome(
                        tool_call_id=tc.id,
                        name=tc.name,
                        content=f"ERROR: {exc}",
                        is_error=True,
                    )
                )

        if ctx.submitted is not None:
            return ctx.submitted

        if not outcomes:
            convo.add_user_nudge(
                "Please call the `submit` tool now with the required JSON fields to complete this phase."
            )
            continue

        convo.add_tool_results(outcomes)

    raise RuntimeError(f"{ctx.phase}: failed to call `submit` within {max_turns} turns")
