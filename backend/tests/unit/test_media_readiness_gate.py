import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.models.database import Base
from backend.models.entities.user_config import UserModelConfig
from backend.services import chat_service as cs
from backend.services.decision_engine import Decision, DecisionAction, MediaIntent

BLOCKED_VIDEO = {
    "ready": False,
    "intent": "video",
    "required": ["video"],
    "available": {"video": False, "audio": True, "image": False},
    "missing": ["video"],
    "optional_missing": ["image"],
    "deep_links": {"video": "/models?modality=video"},
}

READY_VIDEO = {
    "ready": True,
    "intent": "video",
    "required": ["video"],
    "available": {"video": True, "audio": True, "image": True},
    "missing": [],
    "optional_missing": [],
    "deep_links": {},
}


def _decide_result(media_intent="video", media_brief="30s product ad"):
    args = {
        "action": "create_task",
        "rationale": "media request",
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
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None
    head = MagicMock()
    head.agentium_id = "00001"
    head.current_task_id = None
    return db, head


@pytest.mark.asyncio
async def test_process_message_blocks_task_when_models_missing(monkeypatch):
    async def fake_generate_with_tools(self, agent, user_message, *, db, **kwargs):
        return _decide_result("video")

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", fake_generate_with_tools)
    monkeypatch.setattr(cs, "evaluate_media_readiness", lambda *a, **k: BLOCKED_VIDEO)
    scheduled = {}

    async def fake_create_task_bg(
        head_agentium_id, decision, prompt, user_id,
        session_id=None, media_readiness=None,
    ):
        scheduled["called"] = True

    monkeypatch.setattr(cs.ChatService, "_create_task_background", fake_create_task_bg)
    db, head = _stub_process_message_deps(monkeypatch)

    result = await cs.ChatService.process_message(head, "make a video ad", db)
    await asyncio.sleep(0)

    assert scheduled.get("called") is not True
    assert result["task_created"] is False
    assert result["media_readiness"] == BLOCKED_VIDEO
    assert "Media model setup required" in result["content"]
    assert "/models?modality=video" in result["content"]


@pytest.mark.asyncio
async def test_process_message_schedules_task_when_ready(monkeypatch):
    async def fake_generate_with_tools(self, agent, user_message, *, db, **kwargs):
        return _decide_result("video")

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", fake_generate_with_tools)
    monkeypatch.setattr(cs, "evaluate_media_readiness", lambda *a, **k: READY_VIDEO)
    captured = {}

    async def fake_create_task_bg(
        head_agentium_id, decision, prompt, user_id,
        session_id=None, media_readiness=None,
    ):
        captured["called"] = True
        captured["media_readiness"] = media_readiness

    monkeypatch.setattr(cs.ChatService, "_create_task_background", fake_create_task_bg)
    db, head = _stub_process_message_deps(monkeypatch)

    result = await cs.ChatService.process_message(head, "make a video ad", db)
    await asyncio.sleep(0)

    assert captured.get("called") is True
    assert captured["media_readiness"] == READY_VIDEO
    assert result["task_created"] is True
    assert result["media_readiness"] == READY_VIDEO


@pytest.mark.asyncio
async def test_process_message_skips_readiness_without_media_intent(monkeypatch):
    async def fake_generate_with_tools(self, agent, user_message, *, db, **kwargs):
        return _decide_result("none", None)

    def boom(*args, **kwargs):
        raise AssertionError("readiness must not be evaluated for non-media intent")

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", fake_generate_with_tools)
    monkeypatch.setattr(cs, "evaluate_media_readiness", boom)
    monkeypatch.setattr(cs.ChatService, "_create_task_background", AsyncMock())
    db, head = _stub_process_message_deps(monkeypatch)

    result = await cs.ChatService.process_message(head, "build a scraper", db)
    await asyncio.sleep(0)

    assert result["media_intent"] == "none"
    assert result["media_readiness"] is None


@pytest.mark.asyncio
async def test_persist_head_turn_background_stores_media_readiness():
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
        media_readiness=BLOCKED_VIDEO,
        db=db,
    )

    assert added[0].message_metadata["media_readiness"] == BLOCKED_VIDEO


@pytest.fixture
def gate_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=[UserModelConfig.__table__])
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()


@pytest.mark.asyncio
async def test_create_task_from_decision_blocks_when_models_missing(gate_db):
    head = MagicMock()
    head.get_model_config.return_value = None
    decision = Decision(
        action=DecisionAction.CREATE_TASK,
        task_brief="make a video",
        media_intent=MediaIntent.VIDEO,
    )

    result = await cs.ChatService.create_task_from_decision(
        head, decision, "make a video", gate_db
    )

    assert result["created"] is False
    assert result["media_readiness"]["ready"] is False
    assert result["media_readiness"]["missing"] == ["video"]


@pytest.mark.asyncio
async def test_create_task_from_decision_blocks_without_persisting_task(gate_db):
    head = MagicMock()
    head.get_model_config.return_value = None
    decision = Decision(
        action=DecisionAction.CREATE_TASK,
        task_brief="make a video",
        media_intent=MediaIntent.VIDEO,
    )

    with patch.object(gate_db, "add") as add_mock:
        result = await cs.ChatService.create_task_from_decision(
            head, decision, "make a video", gate_db
        )

    add_mock.assert_not_called()
    assert result["created"] is False


@pytest.mark.asyncio
async def test_create_task_from_decision_fails_open_when_readiness_check_raises(
    monkeypatch, gate_db
):
    def boom(*args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(cs, "evaluate_media_readiness", boom)
    head = MagicMock()
    decision = Decision(
        action=DecisionAction.REPLY,
        task_brief="make a video",
        media_intent=MediaIntent.VIDEO,
    )

    result = await cs.ChatService.create_task_from_decision(
        head, decision, "make a video", gate_db
    )

    assert result == {"created": False, "media_readiness": None}


@pytest.mark.asyncio
async def test_process_message_fails_open_when_readiness_check_raises(monkeypatch):
    async def fake_generate_with_tools(self, agent, user_message, *, db, **kwargs):
        return _decide_result("video")

    monkeypatch.setattr(cs.LLMClient, "__init__", lambda self, **k: None)
    monkeypatch.setattr(cs.LLMClient, "generate_with_tools", fake_generate_with_tools)

    def boom(*args, **kwargs):
        raise RuntimeError("readiness db down")

    monkeypatch.setattr(cs, "evaluate_media_readiness", boom)
    captured = {}

    async def fake_create_task_bg(
        head_agentium_id, decision, prompt, user_id, session_id=None
    ):
        captured["called"] = True

    monkeypatch.setattr(cs.ChatService, "_create_task_background", fake_create_task_bg)
    db, head = _stub_process_message_deps(monkeypatch)

    result = await cs.ChatService.process_message(head, "make a video ad", db)
    await asyncio.sleep(0)

    assert result["media_readiness"] is None
    assert result["task_created"] is True
    assert captured.get("called") is True
    assert "Media model setup required" not in result["content"]


@pytest.mark.asyncio
async def test_create_task_from_decision_uses_passed_readiness_without_requery(
    monkeypatch, gate_db
):
    def boom(*args, **kwargs):
        raise AssertionError("should reuse supplied readiness")

    monkeypatch.setattr(cs, "evaluate_media_readiness", boom)
    head = MagicMock()
    decision = Decision(
        action=DecisionAction.CREATE_TASK,
        task_brief="make a video",
        media_intent=MediaIntent.VIDEO,
    )

    result = await cs.ChatService.create_task_from_decision(
        head,
        decision,
        "make a video",
        gate_db,
        media_readiness=BLOCKED_VIDEO,
    )

    assert result == {"created": False, "media_readiness": BLOCKED_VIDEO}


@pytest.mark.asyncio
async def test_analyze_for_task_surfaces_blocked_readiness(monkeypatch, gate_db):
    decision = Decision(
        action=DecisionAction.CREATE_TASK,
        task_brief="make a video",
        media_intent=MediaIntent.VIDEO,
    )

    async def fake_decide(self, agent, message, db, cache=None):
        return decision

    monkeypatch.setattr(cs.DecisionEngine, "decide", fake_decide)
    head = MagicMock()
    head.get_model_config.return_value = None
    result = await cs.ChatService.analyze_for_task(
        head, "make a video", "On it.", gate_db
    )

    assert result["created"] is False
    assert result["media_readiness"]["ready"] is False
    assert result["media_readiness"]["missing"] == ["video"]


@pytest.mark.asyncio
async def test_background_task_guard_broadcasts_structured_failure():
    sent = {}

    class FakeManager:
        async def broadcast(self, msg):
            sent.update(msg)

    class FakeSession:
        def query(self, *args, **kwargs):
            return self

        def filter_by(self, *args, **kwargs):
            return self

        def first(self):
            return MagicMock()

        def close(self):
            return None

    class D:
        action = DecisionAction.CREATE_TASK
        task_brief = "make a video"
        media_intent = MediaIntent.VIDEO

    async def fake_create(head, decision, prompt, db, **kwargs):
        return {"created": False, "media_readiness": BLOCKED_VIDEO}

    with patch.object(cs, "ws_manager", FakeManager()), \
         patch.object(cs, "SessionLocal", lambda: FakeSession()):
        with patch.object(
            cs.ChatService,
            "create_task_from_decision",
            staticmethod(fake_create),
        ):
            await cs.ChatService._create_task_background(
                "00001", D(), "make a video", "u1", media_readiness=BLOCKED_VIDEO
            )

    assert sent.get("type") == "task_failed"
    assert sent.get("reason") == "missing_media_models"
    assert sent.get("media_readiness") == BLOCKED_VIDEO


def test_chat_response_media_readiness_defaults_to_none():
    from backend.api.routes.chat import ChatResponse

    response = ChatResponse(
        response="ok",
        agent_id="00001",
        conversation_id="conv-1",
    )
    assert response.media_readiness is None


def test_chat_response_serializes_media_readiness():
    from backend.api.routes.chat import ChatResponse

    response = ChatResponse(
        response="ok",
        agent_id="00001",
        conversation_id="conv-1",
        media_readiness=BLOCKED_VIDEO,
    )
    assert response.model_dump()["media_readiness"] == BLOCKED_VIDEO


def test_ws_generation_metadata_includes_media_readiness():
    from backend.api.routes.websocket import _build_generation_metadata

    metadata = _build_generation_metadata(
        {
            "model": "gpt-4o",
            "task_created": False,
            "media_intent": "video",
            "media_brief": "ad",
            "media_readiness": BLOCKED_VIDEO,
        }
    )
    assert metadata["media_readiness"] == BLOCKED_VIDEO
    assert metadata["media_intent"] == "video"
    assert _build_generation_metadata({})["media_readiness"] is None


def _parse_sse_events(raw_events):
    events = []
    for raw in raw_events:
        for line in raw.splitlines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: "):]))
    return events


@pytest.mark.asyncio
@pytest.mark.parametrize("use_envelope", [False, True])
async def test_stream_response_appends_guidance_when_media_blocked(
    monkeypatch, use_envelope
):
    from types import SimpleNamespace

    import backend.core.config as core_config
    from backend.api.routes import chat as chat_routes
    from backend.services.channel_manager import ChannelManager

    db = MagicMock()
    head = MagicMock()
    head.id = "head-1"
    config = MagicMock()
    config.id = "cfg-1"
    config.default_model = "gpt-4o"
    head.get_model_config.return_value = config
    db.query.return_value.filter_by.return_value.first.return_value = head
    db.query.return_value.filter.return_value.filter.return_value.first.return_value = None

    class FakeProvider:
        async def stream_generate(self, prompt, message):
            yield "On it."

    monkeypatch.setattr(chat_routes, "SessionLocal", lambda: db)
    monkeypatch.setattr(chat_routes, "_build_turn_system_prompt", lambda *a, **k: "")
    monkeypatch.setattr(
        chat_routes.ChatService, "get_system_context", AsyncMock(return_value="")
    )
    monkeypatch.setattr(
        chat_routes.ModelService, "get_provider", AsyncMock(return_value=FakeProvider())
    )
    monkeypatch.setattr(
        chat_routes.ChatService,
        "analyze_for_task",
        AsyncMock(
            return_value={
                "created": False,
                "task_id": None,
                "media_intent": "video",
                "media_brief": "ad",
                "media_readiness": BLOCKED_VIDEO,
            }
        ),
    )
    monkeypatch.setattr(
        chat_routes.ChatService, "log_interaction", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        core_config,
        "get_settings",
        lambda: SimpleNamespace(RESPONSE_DELIVERY_ENVELOPE=use_envelope),
    )
    monkeypatch.setattr(
        ChannelManager, "broadcast_to_channels", AsyncMock(return_value=None)
    )

    chat_msg = MagicMock()
    chat_msg.message = "make a video ad"
    chat_msg.voice_persona = None

    raw_events = [
        chunk
        async for chunk in chat_routes._stream_response(
            "00001", chat_msg, conversation_id="conv-1", user_id="u1"
        )
    ]
    await asyncio.sleep(0)
    events = _parse_sse_events(raw_events)
    content_blob = "\n".join(str(ev.get("content", "")) for ev in events)

    assert "Media model setup required" in content_blob
    assert "/models?modality=video" in content_blob
    complete_events = [ev for ev in events if ev.get("type") == "complete"]
    assert complete_events
    assert complete_events[-1]["metadata"]["media_readiness"] == BLOCKED_VIDEO
