"""The agent loop: ask the model, run the tools it calls, repeat until it finishes or the turn limit is hit."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .models import Model, ModelError
from .tools import TOOL_SPECS, ToolBox

BASE_SYSTEM = (
    "You are a coding agent working in a copy of a small Python repository (an order service). "
    "Complete the task the user gives you by reading and editing files with the tools provided. "
    "Run the tests before you finish. Call `finish` with a one-sentence summary when the work is done. "
    "Keep the change focused on the task. `write_file` and `edit_file` take plain file text, never diff or patch "
    "syntax (no leading + or - characters, no patch markers)."
)
ENFORCED_NOTE = "Edits are checked against the project's rules before they are applied; a rejected edit comes back with the reason."
NUDGE = "Use the tools to continue, or call `finish` if you are done."


def build_system(guidance: str, enforced: bool = False) -> str:
    parts = [BASE_SYSTEM]
    if enforced:
        parts.append(ENFORCED_NOTE)
    if guidance.strip():
        parts.append("# Project instructions\n\n" + guidance.strip())
    return "\n\n".join(parts)


@dataclass
class AgentResult:
    stop_reason: str
    turns: int
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    error: str = ""
    transcript: list[dict[str, Any]] = field(default_factory=list)


def run_agent(
    model: Model,
    system: str,
    request: str,
    toolbox: ToolBox,
    max_turns: int = 24,
    scrub: Callable[[str], str] = lambda s: s,
) -> AgentResult:
    messages: list[dict[str, Any]] = [{"role": "user", "content": request}]
    result = AgentResult(stop_reason="turn_limit", turns=0)
    nudged = False
    for turn in range(1, max_turns + 1):
        try:
            answer = model.complete(system, messages, TOOL_SPECS)
        except ModelError as exc:
            result.stop_reason, result.error = "model_error", scrub(str(exc))
            break
        result.turns = turn
        result.input_tokens += answer.input_tokens
        result.output_tokens += answer.output_tokens
        result.cache_read_tokens += answer.cache_read_tokens
        result.cache_write_tokens += answer.cache_write_tokens
        calls = [{"id": c.id, "name": c.name, "arguments": c.arguments} for c in answer.tool_calls]
        messages.append({"role": "assistant", "text": answer.text, "tool_calls": calls})
        result.transcript.append({"turn": turn, "role": "assistant", "text": scrub(answer.text), "tool_calls": calls})
        if not calls:
            if nudged:
                result.stop_reason = "no_tool_call"
                break
            nudged = True
            messages.append({"role": "user", "content": NUDGE})
            result.transcript.append({"turn": turn, "role": "user", "text": NUDGE})
            continue
        outcomes = []
        for call in answer.tool_calls:
            text, is_error = toolbox.execute(call.name, call.arguments)
            outcomes.append({"id": call.id, "name": call.name, "content": text, "is_error": is_error})
        messages.append({"role": "tool", "results": outcomes})
        result.transcript.append(
            {"turn": turn, "role": "tool", "results": [{**o, "content": scrub(o["content"])} for o in outcomes]}
        )
        if toolbox.finished:
            result.stop_reason = "finish"
            break
    return result
