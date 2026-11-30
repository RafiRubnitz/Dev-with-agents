"""Hidden acceptance tests: a model provider that runs agents through `claude -p`.

A fake `claude` executable on PATH records how it was called and replies with canned JSON,
so nothing here touches the network or a real model.
"""

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from harness.config import FileConfigManager
from harness.core.consts import ConfigLayer, ProviderId, StopReason
from harness.core.errors import GatewayError
from harness.core.types import Message, TextBlock, ToolCallBlock, ToolResultBlock
from harness.core.utils.paths import HarnessHome
from harness.models import build_gateway
from tests.consts import USER_ID
from tests.fakes.adapter import FakeAdapter, text_response
from tests.fakes.clock import FakeClock
from tests.fakes.secrets import FakeSecretStore
from tests.utils import make_request, tool_spec

ALIAS = "cc"
FALLBACK_ALIAS = "backup"
REPORTED_COST = 0.42

FAKE = """#!{python}
import json, os, sys
argv = sys.argv[1:]
stdin = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
with open(os.environ["FAKE_CLAUDE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({{"argv": argv, "stdin": stdin}}) + "\\n")
spec = json.load(open(os.environ["FAKE_CLAUDE_SPEC"], encoding="utf-8"))
sys.stdout.write(spec.get("stdout", ""))
sys.stderr.write(spec.get("stderr", ""))
sys.exit(spec.get("code", 0))
"""


class Recorder:
    def __init__(self) -> None:
        self.records = []

    async def record_call(self, record, request, response, error) -> None:
        self.records.append(record)


def _reply(text: str = "", tool_calls: list | None = None) -> dict:
    structured = {"text": text, "tool_calls": tool_calls or []}
    return {
        "stdout": json.dumps(
            {
                "type": "result",
                "subtype": "success",
                "is_error": False,
                "result": json.dumps(structured),
                "structured_output": structured,
                "total_cost_usd": REPORTED_COST,
                "usage": {
                    "input_tokens": 120,
                    "output_tokens": 30,
                    "cache_read_input_tokens": 7,
                    "cache_creation_input_tokens": 5,
                },
                "session_id": "s-1",
            }
        ),
        "code": 0,
    }


@pytest.fixture
def fake_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "claude"
    exe.write_text(FAKE.format(python=sys.executable), encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    log = tmp_path / "claude-calls.jsonl"
    spec = tmp_path / "claude-spec.json"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(log))
    monkeypatch.setenv("FAKE_CLAUDE_SPEC", str(spec))

    class Fake:
        def reply(self, data: dict) -> None:
            spec.write_text(json.dumps(data), encoding="utf-8")

        def calls(self) -> list[dict]:
            if not log.exists():
                return []
            return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    fake = Fake()
    fake.reply(_reply("ok"))
    return fake


@pytest.fixture
async def config(tmp_harness_home: HarnessHome) -> FileConfigManager:
    manager = FileConfigManager(
        tmp_harness_home, secrets=FakeSecretStore({}), env={}, username=USER_ID
    )
    await manager.set(
        f"models.{ALIAS}", {"provider": "claude-code", "id": "claude-sonnet-5-5"}, ConfigLayer.GLOBAL
    )
    await manager.set("limits.retries", 3, ConfigLayer.GLOBAL)
    return manager


def _gateway(config, tmp_path: Path):
    clock = FakeClock()
    logs = tmp_path / "logs"
    logs.mkdir(exist_ok=True)
    gateway = build_gateway(config, clock, logs)
    recorder = Recorder()
    gateway.add_sink(recorder)
    return gateway, clock, recorder


def _sent(call: dict) -> str:
    return "\n".join(call["argv"]) + "\n" + call["stdin"]


def _texts(response) -> str:
    return "".join(b.text for b in response.content if isinstance(b, TextBlock))


async def test_a_claude_code_model_answers_through_claude_p(config, fake_claude, tmp_path):
    fake_claude.reply(_reply("hello from claude"))
    gateway, _, _ = _gateway(config, tmp_path)

    response = await gateway.complete(make_request("hi there", model=ALIAS))

    assert "hello from claude" in _texts(response)
    assert response.stop_reason is StopReason.END
    calls = fake_claude.calls()
    assert len(calls) == 1
    assert "-p" in calls[0]["argv"] or "--print" in calls[0]["argv"]
    assert "hi there" in _sent(calls[0])


async def test_tokens_are_recorded(config, fake_claude, tmp_path):
    gateway, _, recorder = _gateway(config, tmp_path)

    response = await gateway.complete(make_request(model=ALIAS))

    assert response.usage.input == 120
    assert response.usage.output == 30
    assert recorder.records[-1].usage.output == 30


async def test_calls_cost_nothing_in_the_budget(config, fake_claude, tmp_path):
    """A subscription: the dollar budget counts these calls as 0, whatever claude reports."""
    gateway, _, recorder = _gateway(config, tmp_path)

    response = await gateway.complete(make_request(model=ALIAS))

    assert response.cost_usd == 0
    assert recorder.records[-1].cost_usd == 0


async def test_claude_codes_own_tools_are_off(config, fake_claude, tmp_path):
    gateway, _, _ = _gateway(config, tmp_path)

    await gateway.complete(make_request(model=ALIAS, tools=[tool_spec("read_file")]))

    argv = fake_claude.calls()[0]["argv"]
    off = ("--tools=" in argv) or any(
        a == "--tools" and i + 1 < len(argv) and argv[i + 1] == "" for i, a in enumerate(argv)
    )
    assert off, f"claude's built-in tools must be disabled (--tools \"\"); argv was {argv}"


async def test_harness_tools_are_offered_and_tool_calls_come_back(config, fake_claude, tmp_path):
    fake_claude.reply(
        _reply("reading it", [{"name": "read_file", "input": {"path": "notes/a.txt"}}])
    )
    gateway, _, _ = _gateway(config, tmp_path)

    response = await gateway.complete(
        make_request("open the notes", model=ALIAS, tools=[tool_spec("read_file")])
    )

    assert "read_file" in _sent(fake_claude.calls()[0])
    calls = [b for b in response.content if isinstance(b, ToolCallBlock)]
    assert [(c.name, c.input) for c in calls] == [("read_file", {"path": "notes/a.txt"})]
    assert calls[0].id
    assert response.stop_reason is StopReason.TOOL_CALL


async def test_the_whole_conversation_is_sent(config, fake_claude, tmp_path):
    gateway, _, _ = _gateway(config, tmp_path)
    request = make_request("third: what now?", model=ALIAS)
    call = ToolCallBlock(id="call_9", name="read_file", input={"path": "x"})
    request.messages[:0] = [
        Message(role="user", content=[TextBlock(text="first: the alpha question")]),
        Message(role="assistant", content=[TextBlock(text="second: the beta answer"), call]),
        Message(
            role="user",
            content=[
                ToolResultBlock(call_id="call_9", content=[TextBlock(text="gamma file body")])
            ],
        ),
    ]

    await gateway.complete(request)

    sent = _sent(fake_claude.calls()[0])
    for part in ("the alpha question", "the beta answer", "gamma file body", "what now?"):
        assert part in sent


async def test_not_installed_fails_at_once_with_a_clear_message(
    config, fake_claude, tmp_path, monkeypatch
):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    gateway, clock, _ = _gateway(config, tmp_path)

    with pytest.raises(GatewayError) as raised:
        await gateway.complete(make_request(model=ALIAS))

    message = raised.value.message.lower()
    assert "claude" in message and "install" in message
    assert not raised.value.retryable
    assert clock.sleeps == []


async def test_not_logged_in_is_not_retried(config, fake_claude, tmp_path):
    fake_claude.reply({"stdout": "", "stderr": "Not logged in · Please run /login\n", "code": 1})
    gateway, clock, _ = _gateway(config, tmp_path)

    with pytest.raises(GatewayError) as raised:
        await gateway.complete(make_request(model=ALIAS))

    assert "log" in raised.value.message.lower()
    assert len(fake_claude.calls()) == 1
    assert clock.sleeps == []


async def test_not_installed_falls_back_to_the_fallback_model(
    config, fake_claude, tmp_path, monkeypatch
):
    await config.set(
        f"models.{FALLBACK_ALIAS}",
        {"provider": "anthropic", "id": "claude-haiku-5-5"},
        ConfigLayer.GLOBAL,
    )
    await config.set(f"models.{ALIAS}.fallback", [FALLBACK_ALIAS], ConfigLayer.GLOBAL)
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    gateway, clock, _ = _gateway(config, tmp_path)
    backup = FakeAdapter([text_response("answer from the fallback")], provider=ProviderId.ANTHROPIC)
    gateway._adapters[ProviderId.ANTHROPIC] = backup  # noqa: SLF001 - no network in tests

    response = await gateway.complete(make_request(model=ALIAS))

    assert "answer from the fallback" in _texts(response)
    assert len(backup.requests) == 1
    assert clock.sleeps == []
