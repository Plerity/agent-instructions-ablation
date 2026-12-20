"""Model adapters. A model takes a system prompt, a neutral message list and a tool list, and returns one Turn.

Neutral messages are plain dicts:

    {"role": "user", "content": str}
    {"role": "assistant", "text": str, "tool_calls": [{"id", "name", "arguments"}]}
    {"role": "tool", "results": [{"id", "name", "content", "is_error"}]}

Only the standard library is used for HTTP, so the harness has no runtime dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import time
from typing import Any, Callable, Protocol
import urllib.error
import urllib.request


class ModelError(RuntimeError):
    """The model could not be reached or answered with an error. The message never holds credentials."""


class ToolCallParseError(ModelError):
    """The server could not parse the model's tool call. Asking again would give the same answer, so it is not retried."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Turn:
    text: str
    tool_calls: list[ToolCall]
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    stop_reason: str = ""


class Model(Protocol):
    name: str

    def complete(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Turn: ...


def _post_json(url: str, body: dict[str, Any], headers: dict[str, str], timeout: float, retries: int = 4) -> dict[str, Any]:
    payload = json.dumps(body).encode("utf-8")
    last = "no attempt"
    for attempt in range(retries):
        request = urllib.request.Request(url, data=payload, headers={"content-type": "application/json", **headers}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            last = f"HTTP {exc.code}: {detail}"
            if "error parsing tool call" in detail:
                raise ToolCallParseError(last) from None
            if exc.code not in (408, 409, 429, 500, 502, 503, 504, 529):
                raise ModelError(last) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            last = f"{type(exc).__name__}"
        time.sleep(min(2 ** attempt * 2, 30))
    raise ModelError(f"gave up after {retries} attempts: {last}")


class AnthropicModel:
    """The Messages API with tool use, through urllib. The key is read from the environment by the caller."""

    def __init__(self, model_id: str, api_key: str, base_url: str = "https://api.anthropic.com", max_tokens: int = 4096, temperature: float | None = 0.0) -> None:
        if not api_key:
            raise ModelError("ANTHROPIC_API_KEY is not set")
        self.name = f"anthropic:{model_id}"
        self.model_id = model_id
        self._key = api_key
        self._url = base_url.rstrip("/") + "/v1/messages"
        self._max_tokens = max_tokens
        self._temperature = temperature

    @property
    def temperature(self) -> float | None:
        """The temperature the API accepted (None if it was dropped after the API refused it)."""
        return self._temperature

    @staticmethod
    def _convert(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for message in messages:
            if message["role"] == "user":
                out.append({"role": "user", "content": [{"type": "text", "text": message["content"]}]})
            elif message["role"] == "assistant":
                blocks: list[dict[str, Any]] = []
                if message["text"]:
                    blocks.append({"type": "text", "text": message["text"]})
                for call in message["tool_calls"]:
                    blocks.append({"type": "tool_use", "id": call["id"], "name": call["name"], "input": call["arguments"]})
                out.append({"role": "assistant", "content": blocks})
            else:
                blocks = [
                    {"type": "tool_result", "tool_use_id": r["id"], "content": r["content"], "is_error": bool(r["is_error"])}
                    for r in message["results"]
                ]
                out.append({"role": "user", "content": blocks})
        if out:
            out[-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}
        return out

    def complete(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Turn:
        body: dict[str, Any] = {
            "model": self.model_id,
            "max_tokens": self._max_tokens,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "tools": [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools],
            "messages": self._convert(messages),
        }
        if self._temperature is not None:
            body["temperature"] = self._temperature
        headers = {"x-api-key": self._key, "anthropic-version": "2023-06-01"}
        try:
            data = _post_json(self._url, body, headers, timeout=300)
        except ModelError as exc:
            if "temperature" in str(exc) and self._temperature is not None:
                self._temperature = None
                body.pop("temperature", None)
                data = _post_json(self._url, body, headers, timeout=300)
            else:
                raise
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        calls = [ToolCall(b["id"], b["name"], b.get("input") or {}) for b in data.get("content", []) if b.get("type") == "tool_use"]
        usage = data.get("usage", {})
        return Turn(
            text=text,
            tool_calls=calls,
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
            cache_read_tokens=int(usage.get("cache_read_input_tokens", 0) or 0),
            cache_write_tokens=int(usage.get("cache_creation_input_tokens", 0) or 0),
            stop_reason=str(data.get("stop_reason", "")),
        )


class OllamaModel:
    """A local model through an Ollama server's /api/chat with tools. Thinking is off (low for gpt-oss, which cannot switch it off); sampling is greedy."""

    def __init__(self, model_id: str, base_url: str = "http://localhost:11434", seed: int = 0, max_tokens: int = 4096, timeout: float = 900.0) -> None:
        self.name = f"ollama:{model_id}"
        self.model_id = model_id
        self._url = base_url.rstrip("/") + "/api/chat"
        self._seed = seed
        self._max_tokens = max_tokens
        self._timeout = timeout
        self.temperature: float | None = 0.0

    @staticmethod
    def _convert(system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for message in messages:
            if message["role"] == "user":
                out.append({"role": "user", "content": message["content"]})
            elif message["role"] == "assistant":
                entry: dict[str, Any] = {"role": "assistant", "content": message["text"]}
                if message["tool_calls"]:
                    entry["tool_calls"] = [{"function": {"name": c["name"], "arguments": c["arguments"]}} for c in message["tool_calls"]]
                out.append(entry)
            else:
                for result in message["results"]:
                    out.append({"role": "tool", "tool_name": result["name"], "content": result["content"]})
        return out

    def complete(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Turn:
        body = {
            "model": self.model_id,
            "messages": self._convert(system, messages),
            "tools": [{"type": "function", "function": t} for t in tools],
            "stream": False,
            "think": "low" if self.model_id.startswith("gpt-oss") else False,
            "options": {"temperature": 0, "seed": self._seed, "num_predict": self._max_tokens},
        }
        try:
            data = _post_json(self._url, body, {}, timeout=self._timeout)
        except ToolCallParseError:
            # The model emitted a malformed tool call. Treat the turn as text only; the loop asks it to continue.
            return Turn(text="(my last reply was not a valid tool call)", tool_calls=[], stop_reason="tool_call_parse_error")
        message = data.get("message", {})
        calls: list[ToolCall] = []
        for index, raw in enumerate(message.get("tool_calls") or []):
            function = raw.get("function", {})
            arguments = function.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    arguments = {}
            calls.append(ToolCall(f"call_{index}", str(function.get("name", "")), arguments))
        return Turn(
            text=message.get("content") or "",
            tool_calls=calls,
            input_tokens=int(data.get("prompt_eval_count", 0) or 0),
            output_tokens=int(data.get("eval_count", 0) or 0),
            stop_reason=str(data.get("done_reason", "")),
        )


class ScriptedModel:
    """A model that replays a fixed script. Each step is a Turn or a function of the messages so far."""

    def __init__(self, steps: list[Turn | Callable[[list[dict[str, Any]]], Turn]], name: str = "scripted:test") -> None:
        self.name = name
        self._steps = list(steps)
        self.calls = 0

    def complete(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Turn:
        if self.calls >= len(self._steps):
            return Turn(text="done", tool_calls=[])
        step = self._steps[self.calls]
        self.calls += 1
        return step(messages) if callable(step) else step


@dataclass
class ModelSpec:
    kind: str
    model_id: str
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def tag(self) -> str:
        return f"{self.kind}-{self.model_id}".replace(":", "-").replace("/", "-")


def parse_model_spec(spec: str) -> ModelSpec:
    kind, _, model_id = spec.partition(":")
    if kind not in ("anthropic", "ollama") or not model_id:
        raise ValueError(f"model must look like anthropic:<id> or ollama:<name>, got {spec!r}")
    return ModelSpec(kind, model_id)


def build_model(spec: str, *, api_key: str = "", ollama_url: str = "http://localhost:11434", seed: int = 0) -> Model:
    parsed = parse_model_spec(spec)
    if parsed.kind == "anthropic":
        return AnthropicModel(parsed.model_id, api_key)
    return OllamaModel(parsed.model_id, base_url=ollama_url, seed=seed)
