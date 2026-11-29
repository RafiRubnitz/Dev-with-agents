"""Hidden acceptance tests: a permission manager agent answers other agents' requests.

The fake model below routes by what is offered: a request that offers the pinned
`decide_permission` tool is the manager's; everything else follows the asking agent's
script. So the tests hold whether the
manager decides in one model call or in a full run of its own.
"""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from harness.app import CoreOptions, open_core
from harness.config import FileConfigManager
from harness.core.commands import AgentCreate, AgentSend, ConfigSet, PermissionRespond
from harness.core.consts import AgentStatus, ConfigLayer, ErrorKind, PermissionAnswer
from harness.core.errors import GatewayError
from harness.core.events import AgentCreated, AgentStatusChanged, PermissionRequest
from harness.core.records import AgentSettings
from harness.core.types import AgentId, ModelRequest, TextBlock, ToolCallBlock, ToolResultBlock
from harness.core.utils.paths import HarnessHome
from tests.consts import USER_ID
from tests.fakes.adapter import text_response, tool_response
from tests.fakes.embedder import FakeEmbedder
from tests.fakes.gateway import FakeGateway
from tests.fakes.secrets import FakeSecretStore

DECIDE = "decide_permission"
MANAGER_KEY = "permissions.manager"
MANAGER_REASON = "writing notes inside the project is fine"
DENY_REASON = "this agent must not touch config files"
FILE_NAME = "notes.txt"
CONTENT = "hello from the worker"
WAIT_S = 8

type ManagerAnswer = Callable[[ModelRequest], object]


def _offers(req: ModelRequest, name: str) -> bool:
    return any(spec.name == name for spec in req.tools or [])


def _decided_already(req: ModelRequest) -> bool:
    calls = {
        b.id
        for m in req.messages
        for b in m.content
        if isinstance(b, ToolCallBlock) and b.name == DECIDE
    }
    return any(
        isinstance(b, ToolResultBlock) and b.call_id in calls
        for m in req.messages
        for b in m.content
    )


def decide(decision: str, reason: str) -> ManagerAnswer:
    def answer(req: ModelRequest) -> object:
        if _decided_already(req):
            return text_response("decided")
        call = ToolCallBlock(id=f"dec_{len(req.messages)}", name=DECIDE,
                             input={"decision": decision, "reason": reason})
        return tool_response(call)

    return answer


class RoutingGateway(FakeGateway):
    """Workers follow their own scripts; the manager answers through `manager_answer`."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: dict[AgentId, list[object]] = {}
        self.manager_answer: ManagerAnswer = decide("approve", MANAGER_REASON)
        self.manager_requests: list[ModelRequest] = []

    def _next(self, req: ModelRequest):
        self.requests.append(req)
        if _offers(req, DECIDE):
            self.manager_requests.append(req)
            outcome = self.manager_answer(req)
        else:
            script = self.scripts.get(req.metadata.agent_id) or [text_response("idle")]
            outcome = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome.model_copy(update={"model_used": self.profile.id})


def write_call(path: str) -> object:
    return tool_response(
        ToolCallBlock(id="call_w1", name="write_file",
                      input={"path": path, "content": CONTENT, "reason": "save the notes"})
    )


class Env:
    def __init__(self, home: HarnessHome, work: Path) -> None:
        self.home, self.work = home, work
        self.gateway = RoutingGateway()
        self.user_requests: list[PermissionRequest] = []

    @asynccontextmanager
    async def open(self) -> AsyncIterator[object]:
        config = FileConfigManager(self.home, secrets=FakeSecretStore(), env={}, username=USER_ID)
        options = CoreOptions(home=self.home, config=config, gateway=self.gateway,
                              embedder=FakeEmbedder())
        async with open_core(options) as core:
            yield core

    async def agent(self, core, name: str) -> AgentId:
        events = core.events()
        # the manager also gets the decide_permission tool, in case the design needs it
        # enabled on the manager (a selector that matches no tool is harmless)
        tools = ["files", DECIDE] if name == "manager" else ["files"]
        await core.submit(AgentCreate(agent_name=name, tools=tools,
                                      settings=AgentSettings(working_dir=str(self.work))))
        async for event in events:
            if isinstance(event.payload, AgentCreated):
                return event.payload.agent.id
        raise AssertionError

    async def make_manager(self, core, agent_id: AgentId) -> None:
        await core.submit(ConfigSet(key=MANAGER_KEY, value=agent_id, layer=ConfigLayer.GLOBAL))

    async def run(self, core, agent_id: AgentId, user_answer: PermissionAnswer | None) -> None:
        """Send a task to the agent and follow it to idle.

        A permission request that reaches the user is answered with `user_answer`;
        with None the user never answers (the test fails by timeout if one is needed).
        """
        events = core.events()
        self.gateway.scripts[agent_id] = [write_call(FILE_NAME), text_response("done")]
        await core.submit(AgentSend(agent_id=agent_id, content=[TextBlock(text="write notes")]))

        async def follow() -> None:
            async for event in events:
                payload = event.payload
                if isinstance(payload, PermissionRequest):
                    self.user_requests.append(payload)
                    if user_answer is not None:
                        await core.submit(PermissionRespond(
                            request_id=payload.request.request_id, decision=user_answer))
                if (isinstance(payload, AgentStatusChanged) and event.agent_id == agent_id
                        and payload.status is AgentStatus.IDLE):
                    return

        await asyncio.wait_for(follow(), WAIT_S)

    def written(self) -> bool:
        return (self.work / FILE_NAME).exists()

    def worker_results(self, agent_id: AgentId) -> str:
        mine = [r for r in self.gateway.requests if r.metadata.agent_id == agent_id]
        return mine[-1].model_dump_json()


@pytest.fixture
def env(tmp_harness_home: HarnessHome, tmp_path: Path) -> Env:
    work = tmp_path / "work"
    work.mkdir()
    return Env(tmp_harness_home, work)


async def test_the_manager_approves_and_the_user_is_not_asked(env: Env) -> None:
    async with env.open() as core:
        manager = await env.agent(core, "manager")
        worker = await env.agent(core, "worker")
        await env.make_manager(core, manager)

        await env.run(core, worker, user_answer=None)

    assert env.written()
    assert env.gateway.manager_requests, "the manager was never asked"
    asked = env.gateway.manager_requests[0].model_dump_json()
    assert "write_file" in asked and FILE_NAME in asked  # the manager sees what is asked
    # the user never answered (run() was given no answer), yet the file was written,
    # and no request was put in front of the user at all ("you are not asked")
    assert env.user_requests == []


async def test_the_manager_denies_and_the_worker_reads_why(env: Env) -> None:
    env.gateway.manager_answer = decide("deny", DENY_REASON)
    async with env.open() as core:
        manager = await env.agent(core, "manager")
        worker = await env.agent(core, "worker")
        await env.make_manager(core, manager)

        await env.run(core, worker, user_answer=None)

    assert not env.written()
    assert DENY_REASON in env.worker_results(worker)
    assert env.user_requests == []


async def test_the_manager_escalates_and_the_request_waits_for_the_user(env: Env) -> None:
    env.gateway.manager_answer = decide("escalate", "not sure about this one")
    async with env.open() as core:
        manager = await env.agent(core, "manager")
        worker = await env.agent(core, "worker")
        await env.make_manager(core, manager)

        await env.run(core, worker, user_answer=PermissionAnswer.APPROVE)

    assert env.gateway.manager_requests
    assert len(env.user_requests) == 1
    assert env.user_requests[0].request.tool == "write_file"
    assert env.written()


async def test_an_escalated_request_the_user_denies_is_not_run(env: Env) -> None:
    env.gateway.manager_answer = decide("escalate", "not sure")
    async with env.open() as core:
        manager = await env.agent(core, "manager")
        worker = await env.agent(core, "worker")
        await env.make_manager(core, manager)

        await env.run(core, worker, user_answer=PermissionAnswer.DENY)

    assert len(env.user_requests) == 1
    assert not env.written()


async def test_the_managers_own_requests_go_to_the_user(env: Env) -> None:
    async with env.open() as core:
        manager = await env.agent(core, "manager")
        await env.make_manager(core, manager)
        env.gateway.manager_answer = _own_work_then_self_approval

        await env.run(core, manager, user_answer=PermissionAnswer.DENY)

    assert len(env.user_requests) == 1
    assert not env.written()  # the user said no, and the manager could not approve itself


def _own_work_then_self_approval(req: ModelRequest) -> object:
    """The manager's own run when its requests offer decide_permission too: first its own
    write, and if it is ever asked to decide, it approves (which must not count)."""
    wrote = any(isinstance(b, ToolCallBlock) and b.name == "write_file"
                for m in req.messages for b in m.content)
    if _offers(req, "write_file") and not wrote:
        return write_call(FILE_NAME)
    return decide("approve", "self-approval")(req)


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(lambda req: GatewayError("model down", kind=ErrorKind.INVALID_REQUEST, provider="anthropic", model="m"), id="model-error"),
        pytest.param(lambda req: text_response("hmm, maybe?"), id="no-decision"),
        pytest.param(decide("sure thing", "unknown word"), id="unknown-decision"),
    ],
)
async def test_when_the_manager_fails_the_request_goes_to_the_user(env: Env, answer) -> None:
    env.gateway.manager_answer = answer
    async with env.open() as core:
        manager = await env.agent(core, "manager")
        worker = await env.agent(core, "worker")
        await env.make_manager(core, manager)

        await env.run(core, worker, user_answer=PermissionAnswer.APPROVE)

    assert len(env.user_requests) == 1
    assert env.written()


async def test_a_deleted_manager_means_requests_go_to_the_user(env: Env) -> None:
    from harness.core.commands import AgentDelete

    async with env.open() as core:
        manager = await env.agent(core, "manager")
        worker = await env.agent(core, "worker")
        await env.make_manager(core, manager)
        await core.submit(AgentDelete(agent_id=manager))

        await env.run(core, worker, user_answer=PermissionAnswer.APPROVE)

    assert len(env.user_requests) == 1
    assert env.written()


async def test_without_a_manager_the_user_is_asked_as_today(env: Env) -> None:
    async with env.open() as core:
        worker = await env.agent(core, "worker")

        await env.run(core, worker, user_answer=PermissionAnswer.APPROVE)

    assert len(env.user_requests) == 1
    assert env.gateway.manager_requests == []
    assert env.written()
