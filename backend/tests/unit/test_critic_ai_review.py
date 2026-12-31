import pytest
from unittest.mock import AsyncMock

from backend.services.critic_agents import CriticService
from backend.models.entities.critics import CriticType


@pytest.mark.asyncio
async def test_ai_review_uses_llm_client(monkeypatch):
    service = CriticService()
    captured = {}

    async def fake_generate(self, agent, user_message, **kwargs):
        captured.update(kwargs)
        captured["user_message"] = user_message
        return {"content": '{"verdict":"pass","reason":null,"suggestions":null}'}

    from backend.core import llm_client as lc
    monkeypatch.setattr(lc.LLMClient, "generate", fake_generate)
    critic = type(
        "C", (),
        {"preferred_config_id": "cfg1", "preferred_review_model": "openai:gpt-4o-mini"},
    )()
    task = type("T", (), {"description": "do it"})()
    verdict, reason, suggestions = await service._ai_review(
        None, critic, task, "output", CriticType.OUTPUT
    )
    assert verdict.value == "pass"
    assert captured["thinking_effort"] == "high"
    assert captured["config_id"] == "cfg1"
