import pytest

from backend.services.workflow_planner import WorkflowPlanner


@pytest.mark.asyncio
async def test_llm_parse_uses_content_and_profile(monkeypatch):
    captured = {}

    async def fake_generate(self, agent, user_message, **kwargs):
        captured.update(kwargs)
        captured["agent"] = agent
        return {"content": '[{"intent":"create_reminder","params":{"message":"hi"}}]'}

    from backend.core import llm_client as lc
    monkeypatch.setattr(lc.LLMClient, "generate", fake_generate)
    planner = WorkflowPlanner(model_config_id="cfg1")
    plan = await planner.parse("remind me")
    assert plan.subtasks[0].intent == "create_reminder"
    assert captured["thinking_effort"] == "medium"
    assert captured["config_id"] == "cfg1"
    assert captured["agent"] is None
