"""The two model adapters against a fake HTTP server on this machine: request shape, parsing, retries."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest

from agent_ablation import models
from agent_ablation.models import AnthropicModel, ModelError, OllamaModel, parse_model_spec
from agent_ablation.tools import TOOL_SPECS


class FakeServer:
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                owner.seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": json.loads(body)})
                status, payload = owner.replies.pop(0)
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                return

        self.server = ThreadingHTTPServer(("localhost", 0), Handler)
        self.url = f"http://localhost:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def serve():
    servers = []

    def make(replies):
        servers.append(FakeServer(replies))
        return servers[-1]

    yield make
    for server in servers:
        server.close()


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(models.time, "sleep", lambda s: None)


MESSAGES = [
    {"role": "user", "content": "add a thing"},
    {"role": "assistant", "text": "looking", "tool_calls": [{"id": "t1", "name": "read_file", "arguments": {"path": "a.py"}}]},
    {"role": "tool", "results": [{"id": "t1", "name": "read_file", "content": "print(1)", "is_error": False}]},
]


def test_parse_model_spec():
    spec = parse_model_spec("ollama:gpt-oss:20b")
    assert (spec.kind, spec.model_id, spec.tag) == ("ollama", "gpt-oss:20b", "ollama-gpt-oss-20b")
    assert parse_model_spec("anthropic:claude-x").tag == "anthropic-claude-x"
    for bad in ("claude-x", "other:model", "ollama:"):
        with pytest.raises(ValueError):
            parse_model_spec(bad)


def test_anthropic_request_shape_and_parsing(serve):
    server = serve([(200, {
        "content": [{"type": "text", "text": "ok"}, {"type": "tool_use", "id": "toolu_1", "name": "list_files", "input": {"path": "."}}],
        "usage": {"input_tokens": 120, "output_tokens": 30, "cache_read_input_tokens": 80, "cache_creation_input_tokens": 5},
        "stop_reason": "tool_use",
    })])
    model = AnthropicModel("claude-test", "dummy-key-for-tests", base_url=server.url)
    turn = model.complete("system text", MESSAGES, TOOL_SPECS)
    assert turn.text == "ok" and turn.tool_calls[0].name == "list_files" and turn.tool_calls[0].arguments == {"path": "."}
    assert (turn.input_tokens, turn.output_tokens, turn.cache_read_tokens, turn.cache_write_tokens) == (120, 30, 80, 5)
    request = server.seen[0]
    assert request["path"] == "/v1/messages"
    assert request["headers"]["x-api-key"] == "dummy-key-for-tests" and request["headers"]["anthropic-version"]
    body = request["body"]
    assert body["model"] == "claude-test" and body["temperature"] == 0.0 and body["max_tokens"] == 4096
    assert body["system"][0]["text"] == "system text"
    assert {t["name"] for t in body["tools"]} == {t["name"] for t in TOOL_SPECS}
    assert body["messages"][1]["content"][1] == {"type": "tool_use", "id": "t1", "name": "read_file", "input": {"path": "a.py"}}
    last = body["messages"][2]["content"][0]
    assert last["type"] == "tool_result" and last["tool_use_id"] == "t1" and last["cache_control"] == {"type": "ephemeral"}


def test_anthropic_requires_a_key_and_never_echoes_it_in_errors(serve):
    with pytest.raises(ModelError):
        AnthropicModel("claude-test", "")
    server = serve([(401, {"error": {"message": "invalid x-api-key"}})])
    with pytest.raises(ModelError) as excinfo:
        AnthropicModel("claude-test", "dummy-key-for-tests", base_url=server.url).complete("s", MESSAGES, TOOL_SPECS)
    assert "dummy-key-for-tests" not in str(excinfo.value)


def test_anthropic_retries_rate_limits_then_succeeds(serve):
    ok = {"content": [{"type": "text", "text": "fine"}], "usage": {"input_tokens": 1, "output_tokens": 1}, "stop_reason": "end_turn"}
    server = serve([(429, {"error": "slow down"}), (529, {"error": "overloaded"}), (200, ok)])
    turn = AnthropicModel("claude-test", "k", base_url=server.url).complete("s", MESSAGES, TOOL_SPECS)
    assert turn.text == "fine" and len(server.seen) == 3


def test_anthropic_drops_temperature_when_the_model_refuses_it(serve):
    ok = {"content": [{"type": "text", "text": "fine"}], "usage": {"input_tokens": 1, "output_tokens": 1}, "stop_reason": "end_turn"}
    server = serve([(400, {"error": {"message": "temperature is not supported for this model"}}), (200, ok)])
    model = AnthropicModel("claude-test", "k", base_url=server.url)
    assert model.complete("s", MESSAGES, TOOL_SPECS).text == "fine"
    assert "temperature" in server.seen[0]["body"] and "temperature" not in server.seen[1]["body"]
    assert model.temperature is None  # the run record says the temperature was not applied


def test_the_applied_temperature_is_exposed_for_both_adapters():
    assert AnthropicModel("claude-test", "k").temperature == 0.0
    assert OllamaModel("gpt-oss:20b").temperature == 0.0


def test_anthropic_gives_up_after_repeated_server_errors(serve):
    server = serve([(500, {"error": "boom"})] * 4)
    with pytest.raises(ModelError):
        AnthropicModel("claude-test", "k", base_url=server.url).complete("s", MESSAGES, TOOL_SPECS)
    assert len(server.seen) == 4


def test_ollama_request_shape_and_parsing(serve):
    server = serve([(200, {
        "message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "finish", "arguments": {"summary": "done"}}}]},
        "prompt_eval_count": 200, "eval_count": 15, "done_reason": "stop",
    })])
    turn = OllamaModel("gpt-oss:20b", base_url=server.url, seed=7).complete("system text", MESSAGES, TOOL_SPECS)
    assert turn.tool_calls[0].name == "finish" and turn.tool_calls[0].arguments == {"summary": "done"}
    assert (turn.input_tokens, turn.output_tokens) == (200, 15)
    body = server.seen[0]["body"]
    assert server.seen[0]["path"] == "/api/chat"
    assert body["stream"] is False and body["think"] == "low" and body["options"]["seed"] == 7 and body["options"]["temperature"] == 0
    assert "num_ctx" not in body["options"]
    assert body["messages"][0] == {"role": "system", "content": "system text"}
    assert body["messages"][2]["tool_calls"][0]["function"] == {"name": "read_file", "arguments": {"path": "a.py"}}
    assert body["messages"][3] == {"role": "tool", "tool_name": "read_file", "content": "print(1)"}
    assert body["tools"][0]["type"] == "function" and body["tools"][0]["function"]["name"] == "list_files"


def test_ollama_thinking_is_off_for_other_models_and_string_arguments_are_parsed(serve):
    server = serve([(200, {"message": {"content": "x", "tool_calls": [{"function": {"name": "read_file", "arguments": "{\"path\": \"a.py\"}"}}]}})])
    turn = OllamaModel("qwen3:8b", base_url=server.url).complete("s", MESSAGES, TOOL_SPECS)
    assert server.seen[0]["body"]["think"] is False
    assert turn.tool_calls[0].arguments == {"path": "a.py"} and turn.text == "x"


def test_ollama_malformed_tool_call_becomes_a_text_turn_without_retrying(serve):
    server = serve([(500, {"error": "error parsing tool call: raw='{oops'"})])
    turn = OllamaModel("gpt-oss:20b", base_url=server.url).complete("s", MESSAGES, TOOL_SPECS)
    assert turn.tool_calls == [] and turn.stop_reason == "tool_call_parse_error"
    assert len(server.seen) == 1


def test_scripted_model_replays_and_then_stops():
    model = models.ScriptedModel([models.Turn("a", []), lambda messages: models.Turn(f"seen {len(messages)}", [])])
    assert model.complete("s", [], []).text == "a"
    assert model.complete("s", [{}], []).text == "seen 1"
    assert model.complete("s", [], []).text == "done"


def test_build_model_picks_the_adapter():
    assert isinstance(models.build_model("ollama:x"), OllamaModel)
    assert isinstance(models.build_model("anthropic:y", api_key="k"), AnthropicModel)
    with pytest.raises(ModelError):
        models.build_model("anthropic:y")
