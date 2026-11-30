"""Live check: a real `claude -p` model calls a harness tool and uses its result.

The hidden tests use a fake `claude`, so they only prove the code does what the test
author imagined. This proves the provider works with the real CLI: the model asks for a
harness tool through the provider's protocol (not Claude Code's own tools), and answers
from the tool result in the next call. Exit 0 = pass.
"""

import asyncio
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from harness.config import FileConfigManager
from harness.core.consts import ConfigLayer
from harness.core.types import (
    Message,
    ModelRequest,
    RequestMeta,
    TextBlock,
    ToolCallBlock,
    ToolResultBlock,
    ToolSpec,
)
from harness.core.utils.paths import HarnessHome
from harness.models import build_gateway


class NoSecrets:
    def get(self, name: str) -> str | None:
        return None

    def set(self, name: str, value: str) -> None:
        pass

    def delete(self, name: str) -> None:
        pass


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


WEATHER = ToolSpec(
    name="get_weather",
    description="Current weather for a city.",
    input_schema={"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
)


def meta(step: int) -> RequestMeta:
    return RequestMeta(request_id=f"live-{step}", agent_id="agt_live", run_id="run_live", step=step)


async def main() -> int:
    root = Path(tempfile.mkdtemp())
    home = HarnessHome(root / "home")
    home.ensure()
    config = FileConfigManager(home, secrets=NoSecrets(), env={}, username="live")
    await config.set("models.cc", {"provider": "claude-code", "id": "claude-haiku-5-5"}, ConfigLayer.GLOBAL)
    (root / "logs").mkdir()
    gateway = build_gateway(config, Clock(), root / "logs")

    ask = Message(role="user", content=[TextBlock(text="What is the weather in Haifa right now? Use the get_weather tool.")])
    first = await gateway.complete(ModelRequest(model="cc", messages=[ask], tools=[WEATHER], metadata=meta(1)))
    calls = [b for b in first.content if isinstance(b, ToolCallBlock)]
    if not calls or calls[0].name != "get_weather" or "haifa" not in str(calls[0].input).lower():
        print(f"FAIL: expected a get_weather call for Haifa, got {first.content!r}")
        return 1

    result = Message(role="user", content=[ToolResultBlock(call_id=calls[0].id, content=[TextBlock(text="Haifa: 23 degrees, light wind")])])
    second = await gateway.complete(
        ModelRequest(model="cc", messages=[ask, Message(role="assistant", content=first.content), result], tools=[WEATHER], metadata=meta(2))
    )
    text = "".join(b.text for b in second.content if isinstance(b, TextBlock))
    if "23" not in text:
        print(f"FAIL: the answer did not use the tool result: {second.content!r}")
        return 1
    print("PASS:", text[:200])
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
