"""Live check: with the CLI default agent's 14 tools, a real `claude -p` asks for them.

Reproduces a failure found by hand (2 of 3 runs): with many tools whose names sound like
Claude Code's own (write a file, run a shell), the model said "the tools aren't available"
instead of requesting them through the provider's protocol. Runs TRIALS times; passes only
if every trial requests write_file or shell. Exit 0 = pass.
"""

import asyncio
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from harness.config import FileConfigManager
from harness.core.consts import ConfigLayer
from harness.core.types import Message, ModelRequest, RequestMeta, TextBlock, ToolCallBlock, ToolSpec
from harness.core.utils.paths import HarnessHome
from harness.models import build_gateway

TRIALS = int(os.environ.get("LIVE_TRIALS", "3"))
MODEL = os.environ.get("LIVE_MODEL", "claude-sonnet-5-5")
STR = {"type": "string"}
TOOLS = {
    "read_file": {"path": STR}, "list_dir": {"path": STR}, "glob": {"pattern": STR},
    "grep": {"pattern": STR, "path": STR}, "write_file": {"path": STR, "content": STR},
    "edit_file": {"path": STR, "old": STR, "new": STR}, "delete_file": {"path": STR},
    "restore_deleted": {"path": STR}, "shell": {"command": STR},
    "read_tool_result": {"result_id": STR}, "task_status": {"task_id": STR},
    "task_output": {"task_id": STR}, "task_cancel": {"task_id": STR}, "task_list": {},
}
SPECS = [
    ToolSpec(name=n, description=f"{n.replace('_', ' ')} in the agent's working directory.",
             input_schema={"type": "object", "properties": p})
    for n, p in TOOLS.items()
]
ASK = "Create a python file fizz.py that prints fizzbuzz for 1-15, then run it and show me the output."


class NoSecrets:
    def get(self, name):
        return None

    def set(self, name, value):
        pass


class Clock:
    def now(self):
        return datetime.now(UTC)

    async def sleep(self, seconds):
        await asyncio.sleep(seconds)


async def trial(gateway, i: int) -> bool:
    req = ModelRequest(
        model="cc",
        messages=[Message(role="user", content=[TextBlock(text=ASK)])],
        tools=SPECS,
        metadata=RequestMeta(request_id=f"live-{i}", agent_id="agt_live", run_id="run_live", step=1),
    )
    response = await gateway.complete(req)
    names = [b.name for b in response.content if isinstance(b, ToolCallBlock)]
    ok = bool({"write_file", "shell"} & set(names))
    print(f"trial {i}: {'ok' if ok else 'FAIL'} tool_calls={names} text={str(response.content)[:160]!r}")
    return ok


async def main() -> int:
    root = Path(tempfile.mkdtemp())
    home = HarnessHome(root / "home")
    home.ensure()
    config = FileConfigManager(home, secrets=NoSecrets(), env={}, username="live")
    await config.set("models.cc", {"provider": "claude-code", "id": MODEL}, ConfigLayer.GLOBAL)
    (root / "logs").mkdir()
    gateway = build_gateway(config, Clock(), root / "logs")
    results = [await trial(gateway, i) for i in range(TRIALS)]
    print(f"{sum(results)}/{TRIALS} trials requested the tools")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
