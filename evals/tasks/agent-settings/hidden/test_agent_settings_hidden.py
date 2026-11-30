"""Hidden acceptance tests: settings per agent, inherited from global, with a reset.

Covers the backend the settings window talks to (config manager, commands, gateway);
the Tk widgets themselves are not tested here.
"""

import httpx
import httpx2
import pytest
from pydantic import TypeAdapter

from harness.config import FileConfigManager
from harness.core.commands import AgentCreate, AgentSend, Command, ConfigSet, ConfigSetSecret
from harness.core.consts import AgentStatus, ConfigLayer
from harness.core.errors import ConfigError, GatewayError
from harness.core.events import AgentCreated, AgentStatusChanged
from harness.core.types import AgentId, RequestMeta, TextBlock
from harness.core.utils.paths import HarnessHome
from harness.models import build_gateway
from tests.consts import USER_ID
from tests.fakes.adapter import text_response
from tests.fakes.agent_layers import FakeAgentLayerStore
from tests.fakes.clock import FakeClock
from tests.fakes.secrets import FakeSecretStore
from tests.integration.conftest import CoreKit, next_payload
from tests.fakes.gateway import FakeGateway
from tests.fakes.tools import FakeToolsManager
from tests.utils import make_request

KEY = "agents.defaults.max_steps"
OTHER_KEY = "agents.defaults.max_tokens_per_step"
AGENT_A = AgentId("agt_aaaa")
AGENT_B = AgentId("agt_bbbb")
GLOBAL_KEY = "sk-global-key-000000"
AGENT_KEY = "sk-agent-a-key-11111"


@pytest.fixture
def secrets() -> FakeSecretStore:
    return FakeSecretStore({"anthropic": GLOBAL_KEY})


@pytest.fixture
async def config(tmp_harness_home: HarnessHome, secrets: FakeSecretStore) -> FileConfigManager:
    manager = FileConfigManager(tmp_harness_home, secrets=secrets, env={}, username=USER_ID)
    manager.attach_store(FakeAgentLayerStore())
    await manager.load_agent(AGENT_A, None)
    await manager.load_agent(AGENT_B, None)
    return manager


def _unset_command(key: str, agent_id: AgentId):
    """The reset command, built through the public Command union (as a front end would)."""
    return TypeAdapter(Command).validate_python(
        {"name": "config.unset", "key": key, "layer": "agent", "agent_id": agent_id}
    )


def _value(config: FileConfigManager, key: str, agent_id: AgentId | None):
    return config.get(key, agent_id)


def _source(config: FileConfigManager, key: str, agent_id: AgentId) -> ConfigLayer:
    return config.resolved(agent_id).values[key].layer


async def test_an_agent_value_overrides_global_and_shows_where_it_comes_from(config):
    await config.set(KEY, 5, ConfigLayer.GLOBAL)
    await config.set(KEY, 9, ConfigLayer.AGENT, AGENT_A)

    assert _value(config, KEY, AGENT_A) == 9
    assert _value(config, KEY, AGENT_B) == 5
    assert _source(config, KEY, AGENT_A) is ConfigLayer.AGENT
    assert _source(config, KEY, AGENT_B) is ConfigLayer.GLOBAL


async def test_reset_makes_the_agent_follow_global_again_even_after_global_changes(config):
    await config.set(KEY, 5, ConfigLayer.GLOBAL)
    await config.set(KEY, 9, ConfigLayer.AGENT, AGENT_A)

    await config.unset(KEY, ConfigLayer.AGENT, AGENT_A)
    after_reset = _value(config, KEY, AGENT_A)
    await config.set(KEY, 7, ConfigLayer.GLOBAL)

    assert after_reset == 5
    assert _value(config, KEY, AGENT_A) == 7
    assert _source(config, KEY, AGENT_A) is ConfigLayer.GLOBAL


async def test_reset_of_one_setting_keeps_the_agents_other_settings(config):
    await config.set(KEY, 9, ConfigLayer.AGENT, AGENT_A)
    await config.set(OTHER_KEY, 3, ConfigLayer.AGENT, AGENT_A)

    await config.unset(KEY, ConfigLayer.AGENT, AGENT_A)

    assert _value(config, OTHER_KEY, AGENT_A) == 3
    assert _source(config, OTHER_KEY, AGENT_A) is ConfigLayer.AGENT


async def test_reset_of_one_agent_does_not_touch_another(config):
    await config.set(KEY, 9, ConfigLayer.AGENT, AGENT_A)
    await config.set(KEY, 11, ConfigLayer.AGENT, AGENT_B)

    await config.unset(KEY, ConfigLayer.AGENT, AGENT_A)

    assert _value(config, KEY, AGENT_B) == 11


async def test_an_agent_can_have_its_own_api_key_and_others_keep_the_global_one(config, secrets):
    await config.set_secret("anthropic", AGENT_KEY, agent_id=AGENT_A)

    assert config.secret("anthropic", AGENT_A) == AGENT_KEY
    assert config.secret("anthropic", AGENT_B) == GLOBAL_KEY
    assert config.secret("anthropic") == GLOBAL_KEY
    assert GLOBAL_KEY in secrets.values.values()


async def test_model_calls_use_the_calling_agents_own_key(config, tmp_path, monkeypatch):
    """Through the real gateway and Anthropic adapter; the HTTP layer is replaced."""
    await config.set_secret("anthropic", AGENT_KEY, agent_id=AGENT_A)
    seen: list[str | None] = []

    async def capture(self, request):
        seen.append(request.headers.get("x-api-key"))
        body = b'{"type":"error","error":{"type":"authentication_error","message":"stop"}}'
        return type(request).__module__.startswith("httpx2") and httpx2.Response(
            401, content=body, request=request
        ) or httpx.Response(401, content=body, request=request)

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", capture)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", capture)
    (tmp_path / "logs").mkdir()
    gateway = build_gateway(config, FakeClock(), tmp_path / "logs")

    for agent in (AGENT_A, AGENT_B):
        request = make_request(model="cheap")
        request.metadata = RequestMeta(request_id=f"r-{agent}", agent_id=agent, step=1)
        with pytest.raises(GatewayError):
            await gateway.complete(request)

    assert seen[0] == AGENT_KEY
    assert seen[-1] == GLOBAL_KEY


async def test_the_reset_and_agent_key_commands_work_through_the_core(tmp_harness_home):
    kit = CoreKit(home=tmp_harness_home, gateway=FakeGateway(), tools=FakeToolsManager())
    kit.secrets.values["anthropic"] = GLOBAL_KEY
    async with kit.launch() as core:
        events = core.events()
        await core.submit(AgentCreate(agent_name="settings-tester"))
        agent_id = (await next_payload(events, AgentCreated)).agent.id
        await core.submit(ConfigSet(key=KEY, value=9, layer=ConfigLayer.AGENT, agent_id=agent_id))
        await core.submit(_unset_command(KEY, agent_id))
        await core.submit(
            ConfigSetSecret(secret_name="anthropic", value=AGENT_KEY, agent_id=agent_id)
        )
        await core.submit(ConfigSet(key=KEY, value=4, layer=ConfigLayer.GLOBAL))

    reopened = FileConfigManager(tmp_harness_home, secrets=kit.secrets, env={}, username=USER_ID)
    assert kit.secrets.values["anthropic"] == GLOBAL_KEY
    assert AGENT_KEY in kit.secrets.values.values()
    assert reopened.secret("anthropic", agent_id) == AGENT_KEY
    assert reopened.get(KEY) == 4


# --- the user profile, per agent ---

GLOBAL_PROFILE = "The user is Rafi and prefers short answers."
AGENT_PROFILE = "For this agent: the user wants answers in Hebrew."
NEW_GLOBAL_PROFILE = "The user now prefers detailed answers."
QUESTION = "what is in the repo?"


def _command(payload: dict):
    """A command built through the public Command union, as a front end would."""
    return TypeAdapter(Command).validate_python(payload)


async def test_an_agent_can_have_its_own_profile_and_others_keep_the_global_one(config):
    await config.set_user_profile(GLOBAL_PROFILE)
    await config.set_user_profile(AGENT_PROFILE, AGENT_A)

    assert config.user_profile(AGENT_A) == AGENT_PROFILE
    assert config.user_profile(AGENT_B) == GLOBAL_PROFILE
    assert config.user_profile() == GLOBAL_PROFILE
    assert config.has_own_profile(AGENT_A)
    assert not config.has_own_profile(AGENT_B)


async def test_profile_reset_makes_the_agent_follow_the_global_profile_again(config):
    await config.set_user_profile(GLOBAL_PROFILE)
    await config.set_user_profile(AGENT_PROFILE, AGENT_A)
    await config.set_user_profile(AGENT_PROFILE + " (b)", AGENT_B)

    await config.reset_user_profile(AGENT_A)
    await config.set_user_profile(NEW_GLOBAL_PROFILE)

    assert config.user_profile(AGENT_A) == NEW_GLOBAL_PROFILE
    assert not config.has_own_profile(AGENT_A)
    assert config.user_profile(AGENT_B) == AGENT_PROFILE + " (b)"


async def test_appearance_and_embeddings_stay_global_only(config):
    for key, value in (("embedder.url", "http://localhost:9999"), ("gui.font.size", 14)):
        with pytest.raises(ConfigError):
            await config.set(key, value, ConfigLayer.AGENT, AGENT_A)


async def test_the_model_sees_the_calling_agents_profile(tmp_harness_home):
    kit = CoreKit(home=tmp_harness_home, gateway=FakeGateway(), tools=FakeToolsManager())
    async with kit.launch() as core:
        events = core.events()
        await core.submit(AgentCreate(agent_name="profile-a"))
        agent_a = (await next_payload(events, AgentCreated)).agent.id
        await core.submit(AgentCreate(agent_name="profile-b"))
        agent_b = (await next_payload(events, AgentCreated)).agent.id
        await core.submit(_command({"name": "profile.update", "content": GLOBAL_PROFILE}))
        await core.submit(
            _command({"name": "profile.update", "content": AGENT_PROFILE, "agent_id": agent_a})
        )

        kit.gateway.outcomes = [text_response("ok"), text_response("ok")]
        await _ask(core, agent_a)
        sent_a = kit.gateway.requests[-1].model_dump_json()
        await _ask(core, agent_b)
        sent_b = kit.gateway.requests[-1].model_dump_json()

        await core.submit(_command({"name": "profile.reset", "agent_id": agent_a}))
        kit.gateway.outcomes = [text_response("ok")]
        await _ask(core, agent_a)
        sent_after_reset = kit.gateway.requests[-1].model_dump_json()

    assert AGENT_PROFILE in sent_a and GLOBAL_PROFILE not in sent_a
    assert GLOBAL_PROFILE in sent_b and AGENT_PROFILE not in sent_b
    assert GLOBAL_PROFILE in sent_after_reset and AGENT_PROFILE not in sent_after_reset


async def _ask(core, agent_id) -> None:
    events = core.events()
    await core.submit(AgentSend(agent_id=agent_id, content=[TextBlock(text=QUESTION)]))
    async for event in events:
        payload = event.payload
        if isinstance(payload, AgentStatusChanged) and payload.status is AgentStatus.IDLE:
            return
