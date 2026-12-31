from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.core.llm_client import LLMClient
from backend.services import model_provider as mp


@pytest.mark.asyncio
async def test_llm_client_generate_forwards_thinking_effort(monkeypatch):
    fake = AsyncMock(return_value={"content": "ok", "tokens_used": 1})
    monkeypatch.setattr(mp.ModelService, "generate_with_agent", fake)
    cfg = SimpleNamespace(id="c1", provider="OPENAI", default_model="gpt-6.3-astra", effort="high")
    client = LLMClient()
    client._track_tokens_and_cost = AsyncMock()
    result = await client.generate(
        None, "hello", config_id="c1", system_prompt_override="sys",
        thinking_effort="low",
    )
    assert result["content"] == "ok"
    assert fake.call_args.kwargs["thinking_effort"] == "low"


@pytest.mark.asyncio
async def test_llm_client_with_tools_forwards_thinking_effort(monkeypatch):
    fake = AsyncMock(return_value={"content": "ok", "tokens_used": 1})
    monkeypatch.setattr(mp.ModelService, "generate_with_agent_tools", fake)
    client = LLMClient()
    client._track_tokens_and_cost = AsyncMock()
    agent = SimpleNamespace(agentium_id="00001", preferred_config_id="c1")
    result = await client.generate_with_tools(
        agent, "hello", db=None, config_id="c1", thinking_effort="high",
    )
    assert result["content"] == "ok"
    assert fake.call_args.kwargs["thinking_effort"] == "high"


@pytest.mark.asyncio
async def test_decide_defaults_to_routing_none(monkeypatch):
    captured = {}

    async def fake_gt(self, agent, user_message, **kwargs):
        captured.update(kwargs)
        return {"content": "ok"}

    monkeypatch.setattr(LLMClient, "generate_with_tools", fake_gt)
    client = LLMClient()
    await client.decide(SimpleNamespace(agentium_id="00001"), "hi", db=None)
    assert captured["thinking_effort"] == "none"


@pytest.mark.asyncio
async def test_model_service_generate_allows_none_agent(monkeypatch):
    provider = SimpleNamespace(
        config=SimpleNamespace(id="c1"),
        generate=AsyncMock(return_value={"content": "ok", "tokens_used": 1}),
    )

    async def fake_get_provider(user_id, config_id):
        return provider

    monkeypatch.setattr(mp.ModelService, "get_provider", fake_get_provider)
    from backend.services import api_key_manager as akm_mod
    from backend.core import response_guard as rg_mod
    monkeypatch.setattr(akm_mod.api_key_manager, "mark_key_success", lambda *a, **k: None)
    monkeypatch.setattr(akm_mod.api_key_manager, "record_spend", lambda *a, **k: None)
    monkeypatch.setattr(akm_mod.api_key_manager, "mark_key_failed", lambda *a, **k: None)
    monkeypatch.setattr(rg_mod, "guard_model_response", lambda content, prompt: content)

    result = await mp.ModelService.generate_with_agent(
        None, "hello", system_prompt_override="sys", thinking_effort="low",
    )
    assert result["content"] == "ok"
    assert provider.generate.call_args.kwargs["thinking_effort"] == "low"
