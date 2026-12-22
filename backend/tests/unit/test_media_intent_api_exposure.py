from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.services import chat_service as cs
from backend.services.decision_engine import (
    Decision,
    DecisionAction,
    DecisionEngine,
    MediaIntent,
)


@pytest.mark.asyncio
async def test_analyze_for_task_returns_media_fields_and_attachment_descriptors(
    monkeypatch,
):
    captured = {}

    async def fake_decide(self, agent, message, db, cache=None):
        captured["message"] = message
        return Decision(
            action=DecisionAction.CREATE_TASK,
            rationale="media",
            confidence=0.9,
            media_intent=MediaIntent.VIDEO,
            media_brief="animate these images",
        )

    monkeypatch.setattr(DecisionEngine, "decide", fake_decide)
    monkeypatch.setattr(
        cs.ChatService,
        "create_task_from_decision",
        AsyncMock(return_value={"created": True, "task_id": "T1"}),
    )

    attachments = [
        {
            "name": "story.png",
            "type": "image/png",
            "size": 1234,
            "extracted_text": "SECRET BODY",
        }
    ]
    result = await cs.ChatService.analyze_for_task(
        MagicMock(), "animate these images", "On it.", MagicMock(), attachments=attachments
    )

    assert result["media_intent"] == "video"
    assert result["media_brief"] == "animate these images"
    assert result["task_id"] == "T1"
    msg = captured["message"]
    assert "story.png" in msg
    assert "image/png" in msg
    assert "1234" in msg
    assert "SECRET BODY" not in msg


def test_chat_response_defaults_media_fields():
    from backend.api.routes.chat import ChatResponse

    response = ChatResponse(
        response="ok",
        agent_id="00001",
        conversation_id="conv-1",
    )
    assert response.media_intent == "none"
    assert response.media_brief is None


def test_chat_response_serializes_media_fields():
    from backend.api.routes.chat import ChatResponse

    response = ChatResponse(
        response="ok",
        agent_id="00001",
        conversation_id="conv-1",
        media_intent="audio",
        media_brief="narrate this",
    )
    data = response.model_dump()
    assert data["media_intent"] == "audio"
    assert data["media_brief"] == "narrate this"
