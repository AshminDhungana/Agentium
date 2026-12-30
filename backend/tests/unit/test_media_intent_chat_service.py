import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.services import chat_service as cs
from backend.services.decision_engine import (
    Decision,
    DecisionAction,
    MediaIntent,
)


def _result_with_decide(media_intent="video", media_brief="30s product ad"):
    args = {
        "action": "create_task",
        "rationale": "video request",
        "task_brief": "Make a video",
        "confidence": 0.9,
        "media_intent": media_intent,
        "media_brief": media_brief,
    }
    return {
        "content": "On it.",
        "model": "gpt-4o",
        "messages": [
            {
                "role": "assistant",
                "content": "On it.",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {
                            "name": "decide",
                            "arguments": json.dumps(args),
                        },
                    }
                ],
            }
        ],
    }


def _stub_process_message_deps(monkeypatch):
    monkeypatch.setattr(cs.reincarnation_service, "get_predecessor_context", lambda *a, **k: {})
    monkeypatch.setattr(
        cs.ChatService, "get_cached_system_context", AsyncMock(return_value="")
    )
    monkeypatch.setattr(cs.context_manager, "update_usage", lambda *a, **k: None)
    monkeypatch.setattr(cs.ModelService, "get_provider", AsyncMock(return_value=MagicMock()))
    import backend.services.api_key_manager as akm

    monkeypatch.setattr(akm.api_key_manager, "get_fallback_config_ids", lambda *a, **k: [])
    monkeypatch.setattr(
        cs,
        "evaluate_media_readiness",
        lambda db, user_id, intent: {
            "ready": True,
            "intent": intent,
            "required": ["video", "audio"] if intent == "both" else [intent],
            "available": {"video": True, "audio": True, "image": True},
            "missing": [],
            "optional_missing": [],
            "deep_links": {},
        },
    )
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None
    head = MagicMock()
    head.agentium_id = "00001"
    head.current_task_id = None
    return db, head


@pytest.mark.asyncio
async def test_process_message_surfaces_media_intent(monkeypatch):
    async def fake_generate_with_tools(self, agent, user_message, *, db, **kwargs):
        return _result_with_decide()

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", fake_generate_with_tools)
    monkeypatch.setattr(
        cs.ChatService, "create_task_from_decision", AsyncMock(return_value={})
    )
    captured = {}

    async def fake_create_task_bg(*args, **kwargs):
        captured["called"] = True

    monkeypatch.setattr(cs.ChatService, "_create_task_background", fake_create_task_bg)
    db, head = _stub_process_message_deps(monkeypatch)

    result = await cs.ChatService.process_message(head, "make a video ad", db)
    await asyncio.sleep(0)

    assert result["media_intent"] == "video"
    assert result["media_brief"] == "30s product ad"
    assert captured.get("called") is True


@pytest.mark.asyncio
async def test_process_message_fallback_decision_surfaces_media_intent(monkeypatch):
    async def fake_generate_with_tools(self, agent, user_message, *, db, **kwargs):
        return {"content": "On it.", "model": "x", "messages": []}

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", fake_generate_with_tools)
    monkeypatch.setattr(
        cs.ChatService, "create_task_from_decision", AsyncMock(return_value={})
    )
    monkeypatch.setattr(
        cs.ChatService, "_create_task_background", AsyncMock(return_value=None)
    )
    db, head = _stub_process_message_deps(monkeypatch)

    fallback = Decision(
        action=DecisionAction.REPLY,
        rationale="fallback",
        confidence=0.9,
        media_intent=MediaIntent.AUDIO,
        media_brief="narrate this script",
    )
    fake_engine = MagicMock()
    fake_engine.decide = AsyncMock(return_value=fallback)
    monkeypatch.setattr(cs, "DecisionEngine", lambda: fake_engine)

    result = await cs.ChatService.process_message(head, "narrate this script", db)

    assert fake_engine.decide.called
    assert result["media_intent"] == "audio"
    assert result["media_brief"] == "narrate this script"


@pytest.mark.asyncio
async def test_governance_fast_path_precedes_media_intent(monkeypatch):
    from backend.services.governance_command_service import GovernanceCommandService

    called = {"llm": False}

    async def boom_generate(self, *a, **k):
        called["llm"] = True
        return {}

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", boom_generate)
    monkeypatch.setattr(
        GovernanceCommandService,
        "detect_command",
        classmethod(lambda cls, msg: object()),
    )
    monkeypatch.setattr(
        GovernanceCommandService,
        "execute",
        classmethod(
            lambda cls, cmd, head, db: {
                "content": "Task created.",
                "action": "create_task",
                "task_id": "T1",
            }
        ),
    )
    db, head = _stub_process_message_deps(monkeypatch)

    result = await cs.ChatService.process_message(
        head, "create a task to generate a video", db
    )

    assert result["model"] == "governance-command"
    assert result["media_intent"] == "none"
    assert result["media_brief"] is None
    assert called["llm"] is False


@pytest.mark.asyncio
async def test_persist_head_turn_background_stores_media_fields():
    db = MagicMock()
    added = []
    db.add = lambda obj: added.append(obj)

    await cs.ChatService._persist_head_turn_background(
        "user-1",
        "Done",
        "00001",
        "gpt-4o",
        [],
        media_intent="video",
        media_brief="product ad",
        db=db,
    )

    assert added[0].message_metadata["media_intent"] == "video"
    assert added[0].message_metadata["media_brief"] == "product ad"
