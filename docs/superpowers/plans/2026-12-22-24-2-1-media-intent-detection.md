# 24.2.1 Media Intent Detection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Classify video/audio creation intent from chat turns and attachments by extending the existing Head `decide` tool flow, and expose that classification through `ChatService` and the chat API boundaries.

**Architecture:** Extend the `Decision` contract and `decide` tool schema (ToolRegistry + LLMClient), parse optional `media_intent`/`media_brief` fields in `DecisionEngine._parse`, and surface them from `ChatService.process_message` / `analyze_for_task` without touching the deterministic `GovernanceCommandService` fast-path. Write-path boundaries (WebSocket/REST) forward the new fields in metadata.

**Tech Stack:** Python, pytest, pytest-asyncio, SQLAlchemy, Pydantic, existing LLM tool-calling (`LLMClient`, `ToolRegistry`, `DecisionEngine`).

## Global Constraints

- Spec: `docs/superpowers/specs/2026-12-22-24-2-1-media-intent-detection-design.md`
- No deterministic keyword/MIME fallback classifier; missing/invalid media fields default to `none`.
- No extra LLM round-trip: classification rides on the existing `decide` tool call.
- `GovernanceCommandService` fast-path behavior must remain unchanged and still short-circuits before the LLM.
- No task/model gate, guidance card, cost card, or director dispatch in this task.
- Backward compatibility: existing `decide` payloads omitting media fields must parse cleanly as `media_intent = none`.

---

### Task 1: Decision contract and parsing (`MediaIntent`)

**Files:**
- Modify: `backend/services/decision_engine.py:10-26` and `:97-129`
- Test: `backend/tests/unit/test_media_intent_decision.py` (create)

**Interfaces:**
- Consumes: existing `Decision`, `DecisionAction`, `DecisionEngine._parse(result)`.
- Produces: `MediaIntent` enum (`NONE`, `VIDEO`, `AUDIO`, `BOTH`); `Decision.media_intent: MediaIntent`; `Decision.media_brief: Optional[str]`; `_parse` normalization and low-confidence/error fallback defaults.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_media_intent_decision.py`:

```python
import json

import pytest

from backend.services.decision_engine import (
    Decision,
    DecisionAction,
    DecisionEngine,
    MediaIntent,
)


def _decide_result(media_intent="video", media_brief="make an ad", confidence=0.9):
    args = {
        "action": "create_task",
        "rationale": "media request",
        "task_brief": "Make an ad",
        "confidence": confidence,
        "media_intent": media_intent,
        "media_brief": media_brief,
    }
    return {
        "tool_calls": [
            {
                "function": {
                    "name": "decide",
                    "arguments": json.dumps(args),
                }
            }
        ]
    }


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("video", MediaIntent.VIDEO),
        ("audio", MediaIntent.AUDIO),
        ("both", MediaIntent.BOTH),
        ("none", MediaIntent.NONE),
        ("bogus", MediaIntent.NONE),
        (None, MediaIntent.NONE),
    ],
)
def test_parse_media_intent(raw, expected):
    decision = DecisionEngine._parse(_decide_result(media_intent=raw))
    assert decision.media_intent is expected


def test_parse_media_brief_is_stripped():
    decision = DecisionEngine._parse(_decide_result(media_brief="  product ad  "))
    assert decision.media_brief == "product ad"


def test_parse_drops_media_brief_when_intent_is_none():
    decision = DecisionEngine._parse(
        _decide_result(media_intent="none", media_brief="ignored")
    )
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None


def test_parse_legacy_payload_defaults_to_none():
    result = {
        "tool_calls": [
            {
                "function": {
                    "name": "decide",
                    "arguments": json.dumps(
                        {
                            "action": "create_task",
                            "rationale": "r",
                            "confidence": 0.9,
                        }
                    ),
                }
            }
        ]
    }
    decision = DecisionEngine._parse(result)
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None


class _FakeAgent:
    id = "00001"
    agentium_id = "00001"
    agent_tier = "0xxxx"
    preferred_config_id = None


@pytest.mark.asyncio
async def test_low_confidence_fallback_clears_media_intent():
    async def fake_generate(*args, **kwargs):
        return _decide_result(media_intent="video", confidence=0.1)

    decision = await DecisionEngine().decide(
        _FakeAgent(), "make a video", db=None, _llm=fake_generate
    )
    assert decision.action is DecisionAction.REPLY
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None


@pytest.mark.asyncio
async def test_llm_error_fallback_clears_media_intent():
    async def boom(*args, **kwargs):
        raise RuntimeError("provider down")

    decision = await DecisionEngine().decide(
        _FakeAgent(), "make a video", db=None, _llm=boom
    )
    assert decision.action is DecisionAction.REPLY
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run (from repo root):
```bash
cd backend && python -m pytest tests/unit/test_media_intent_decision.py -v --no-cov
```
Expected: FAIL with `ImportError: cannot import name 'MediaIntent' from 'backend.services.decision_engine'`.

- [ ] **Step 3: Implement the decision contract**

In `backend/services/decision_engine.py`:

Add `MediaIntent` after `DecisionAction`:

```python
class MediaIntent(str, Enum):
    NONE = "none"
    VIDEO = "video"
    AUDIO = "audio"
    BOTH = "both"
```

Extend `Decision` with:

```python
    media_intent: MediaIntent = MediaIntent.NONE
    media_brief: Optional[str] = None
```

In `DecisionEngine._parse`, after `data = json.loads(args)` succeeds and before `return Decision(...)`, add:

```python
        raw_media_intent = str(data.get("media_intent") or "none").strip().lower()
        try:
            media_intent = MediaIntent(raw_media_intent)
        except ValueError:
            media_intent = MediaIntent.NONE

        raw_media_brief = data.get("media_brief")
        media_brief = (
            raw_media_brief.strip()
            if isinstance(raw_media_brief, str) and raw_media_brief.strip()
            else None
        )
        if media_intent is MediaIntent.NONE:
            media_brief = None
```

Pass them to the returned `Decision`:

```python
        return Decision(
            action=DecisionAction(data.get("action", "reply")),
            rationale=data.get("rationale", ""),
            target_tier=data.get("target_tier"),
            task_brief=data.get("task_brief"),
            tools_considered=data.get("tools_considered", []),
            confidence=float(data.get("confidence", 0.0)),
            media_intent=media_intent,
            media_brief=media_brief,
        )
```

No change is needed to the low-confidence/error fallbacks: they construct a fresh `Decision(...)`, which now defaults to `MediaIntent.NONE` / `None`.

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_decision.py tests/unit/test_decision_engine.py -v --no-cov
```
Expected: all selected tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/decision_engine.py backend/tests/unit/test_media_intent_decision.py
git commit -m "feat(24.2.1): add MediaIntent to Decision contract and parser"
```

---

### Task 2: `decide` tool schema and prompt guidance

**Files:**
- Modify: `backend/core/tool_registry.py:1852-1883` (`_decide_tool` + `decide` registration)
- Modify: `backend/core/llm_client.py:617-673` (`DECISION_TOOL` + `decide()` system prompt)
- Test: `backend/tests/unit/test_media_intent_tool_schema.py` (create)

**Interfaces:**
- Consumes: `ToolRegistry().to_openai_tools("0xxxx")`, `LLMClient.DECISION_TOOL`.
- Produces: optional `media_intent` (enum `none|video|audio|both`) and `media_brief` parameters on the Head `decide` tool and the `DecisionEngine` decision tool; prompt guidance telling the model when to emit them.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_media_intent_tool_schema.py`:

```python
from backend.core.llm_client import LLMClient
from backend.core.tool_registry import ToolRegistry


def test_tool_registry_decide_has_media_fields():
    tools = ToolRegistry().to_openai_tools("0xxxx")
    decide = next(t for t in tools if t["function"]["name"] == "decide")
    params = decide["function"]["parameters"]
    props = params["properties"]

    assert props["media_intent"]["enum"] == ["none", "video", "audio", "both"]
    assert props["media_brief"]["type"] == "string"
    assert "media_intent" not in params["required"]
    assert "media_brief" not in params["required"]


def test_llm_client_decision_tool_has_media_fields():
    params = LLMClient.DECISION_TOOL["function"]["parameters"]
    props = params["properties"]

    assert props["media_intent"]["enum"] == ["none", "video", "audio", "both"]
    assert "media_brief" in props
    assert "media_intent" not in params["required"]
    assert "media_brief" not in params["required"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_tool_schema.py -v --no-cov
```
Expected: FAIL with `KeyError: 'media_intent'`.

- [ ] **Step 3: Implement tool schema and prompts**

In `backend/core/tool_registry.py`, change `_decide_tool`:

```python
        async def _decide_tool(
            action=None,
            rationale=None,
            target_tier=None,
            task_brief=None,
            tools_considered=None,
            confidence=None,
            media_intent=None,
            media_brief=None,
        ):
            return {"status": "ok", "recorded": True}
```

Add these parameters to the `parameters={...}` dict for `self.register_tool(name="decide", ...)`:

```python
                "media_intent": {
                    "type": "string",
                    "enum": ["none", "video", "audio", "both"],
                    "description": (
                        "Media creation intent. Use 'video', 'audio', or 'both' only "
                        "when the user asks to create/generate video or audio (including "
                        "from uploaded attachments). Use 'none' for analysis, editing, "
                        "transcription, or unrelated requests."
                    ),
                    "optional": True,
                },
                "media_brief": {
                    "type": "string",
                    "description": (
                        "Short description of the requested media creation when "
                        "media_intent is not 'none'."
                    ),
                    "optional": True,
                },
```

In `backend/core/llm_client.py`, add properties to `DECISION_TOOL["function"]["parameters"]["properties"]`:

```python
                    "media_intent": {
                        "type": "string",
                        "enum": ["none", "video", "audio", "both"],
                        "description": (
                            "Media creation intent. Use 'video', 'audio', or 'both' only "
                            "when the user asks to create/generate video or audio "
                            "(including from uploaded attachments). Use 'none' for "
                            "analysis, editing, transcription, or unrelated requests."
                        ),
                    },
                    "media_brief": {
                        "type": ["string", "null"],
                        "description": (
                            "Short description of the requested media creation when "
                            "media_intent is not 'none'."
                        ),
                    },
```

Leave `required` as `["action", "rationale", "confidence"]`.

Then update the `LLMClient.decide()` system prompt string (lines ~656-663) to append:

```python
            " Also classify media_intent ('none'|'video'|'audio'|'both') and, when "
            "not 'none', media_brief: use video/audio/both only when the user asks "
            "to create/generate video or audio (from the prompt or uploaded "
            "attachments); use none for analysis, editing, transcription, or "
            "unrelated requests."
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_tool_schema.py tests/unit/test_chat_decide_tool.py -v --no-cov
```
Expected: all selected tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/core/tool_registry.py backend/core/llm_client.py backend/tests/unit/test_media_intent_tool_schema.py
git commit -m "feat(24.2.1): extend decide tool schema with media intent fields"
```

---

### Task 3: `ChatService.process_message` classification exposure

**Files:**
- Modify: `backend/services/chat_service.py:22` (import), `:423-443` (prompt), `:557-634` (decision/background ordering), `:682-705` (returns), `:937-1032` (background persist signature/metadata)
- Test: `backend/tests/unit/test_media_intent_chat_service.py` (create)

**Interfaces:**
- Consumes: `Decision.media_intent: MediaIntent`, `Decision.media_brief: Optional[str]`, `ChatService.classify_action_from_result(result)`, `DecisionEngine.decide(...)`, `GovernanceCommandService` fast-path, `_media_and_persist_background(...)`.
- Produces: `process_message` result keys `"media_intent"` (str) and `"media_brief"` (str | None); Head `ChatMessage.message_metadata` keys `"media_intent"` and `"media_brief"`; governance fast-path returns `"media_intent": "none"`, `"media_brief": None`; error/internal returns unchanged.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_media_intent_chat_service.py`:

```python
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.services import chat_service as cs
from backend.services.decision_engine import DecisionAction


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

    from backend.services.decision_engine import Decision, MediaIntent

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
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_chat_service.py -v --no-cov
```
Expected: FAIL — `process_message` result lacks `"media_intent"` and `_persist_head_turn_background` rejects unexpected keyword arguments.

- [ ] **Step 3: Implement ChatService changes**

In `backend/services/chat_service.py`:

1. Update the top-level import at line 22:

```python
from backend.services.decision_engine import (
    Decision,
    DecisionEngine,
    DecisionAction,
    MediaIntent,
)
```

2. Add prompt guidance right after the existing `Always call the \`decide\` tool ...` block (around line 443):

```python
        full_prompt += (
            "\n\nMEDIA INTENT CLASSIFICATION — when the Sovereign asks to create or "
            "generate video or audio (including from uploaded attachments such as "
            "images or scripts), set `media_intent` to 'video', 'audio', or 'both' "
            "and provide a concise `media_brief`. Otherwise set `media_intent` to "
            "'none'. Do NOT flag analysis, editing, transcription, or discussion of "
            "existing media as creation intent."
        )
```

3. In the governance fast-path return dict (lines ~297-304), add:

```python
                    "media_intent": "none",
                    "media_brief": None,
```

4. Move decision classification to just after `clear_chat_request()` (after line 538, before the background summarization block). Add:

```python
        # ── Classify routing + media intent from the same-turn decide call ─────
        decision = ChatService.classify_action_from_result(result)
        # Fallback: the model may not have emitted the `decide` tool call
        # (tool_choice is "auto"). Defaulting to REPLY would silently drop task
        # creation for a real execution request, so run the deterministic
        # decision to be safe.
        if decision.action is DecisionAction.REPLY and decision.rationale == "no_decide_tool_call":
            try:
                decision = await DecisionEngine().decide(head, message, db)
            except Exception as _fb_exc:
                logger.warning(f"[ChatService] fallback decision failed: {_fb_exc}")
                decision = Decision(
                    action=DecisionAction.REPLY,
                    rationale="decide_fallback_error",
                    confidence=0.0,
                )

        media_intent_raw = getattr(decision, "media_intent", MediaIntent.NONE)
        media_intent = (
            media_intent_raw.value
            if isinstance(media_intent_raw, MediaIntent)
            else str(media_intent_raw or "none")
        )
        if media_intent not in ("video", "audio", "both"):
            media_intent = "none"
        media_brief = getattr(decision, "media_brief", None) if media_intent != "none" else None
```

Remove the old `decision = ChatService.classify_action_from_result(result)` and fallback block from lines ~601-611, keeping the `_delegate_actions` tuple and the `if decision.action in _delegate_actions:` block where it is. (Keep the `decision` variable defined by the new block above.)

5. Update the `_media_and_persist_background` call (around line 566) to pass:

```python
                        media_intent=media_intent,
                        media_brief=media_brief,
```

6. Update both return dicts that represent a successful Head response (reincarnation return dict around lines 682-694 and normal return dict around lines 696-705) to include:

```python
            "media_intent": media_intent,
            "media_brief": media_brief,
```

7. Update `_media_and_persist_background` signature to accept and forward:

```python
        media_intent: str = "none",
        media_brief: Optional[str] = None,
```

Pass them in its call to `_persist_head_turn_background`:

```python
        await ChatService._persist_head_turn_background(
            user_id,
            content,
            agent_id,
            model,
            media_urls,
            conversation_id=conversation_id,
            session_id=session_id,
            media_intent=media_intent,
            media_brief=media_brief,
            db=db if use_passed_db else None,
        )
```

8. Update `_persist_head_turn_background` signature to accept:

```python
        media_intent: str = "none",
        media_brief: Optional[str] = None,
```

and include in `message_metadata`:

```python
                    "media_intent": media_intent,
                    "media_brief": media_brief,
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_chat_service.py tests/unit/test_chat_decide_tool.py tests/unit/test_chat_classify.py tests/unit/test_media_intent_decision.py -v --no-cov
```
Expected: all selected tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/chat_service.py backend/tests/unit/test_media_intent_chat_service.py
git commit -m "feat(24.2.1): expose media intent from ChatService.process_message"
```

---

### Task 4: `analyze_for_task` attachment descriptors and API metadata exposure

**Files:**
- Modify: `backend/services/chat_service.py:1034-1051` (`analyze_for_task`)
- Modify: `backend/api/routes/chat.py:65-74` (`ChatResponse`), `:539-548` (non-stream response), `:723` (analyze call), `:768-771` (stream complete metadata), `:812-817` (persisted Head metadata)
- Modify: `backend/api/routes/websocket.py:1100-1113` (`message_end` metadata)
- Test: `backend/tests/unit/test_media_intent_api_exposure.py` (create)

**Interfaces:**
- Consumes: `Decision.media_intent`/`media_brief`, `ChatService.analyze_for_task(...)`.
- Produces: `analyze_for_task(head, prompt, response, db, attachments=None)` returning dict with `media_intent`/`media_brief`; `ChatResponse` optional fields `media_intent: str = "none"`, `media_brief: Optional[str] = None`; SSE `complete` metadata and WebSocket `message_end` metadata forwarding both fields.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_media_intent_api_exposure.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_api_exposure.py -v --no-cov
```
Expected: FAIL — `analyze_for_task` rejects `attachments` keyword; `ChatResponse` has no `media_intent` field.

- [ ] **Step 3: Implement `analyze_for_task` and API exposure**

In `backend/services/chat_service.py`, replace `analyze_for_task` with:

```python
    @staticmethod
    async def analyze_for_task(
        head: HeadOfCouncil,
        prompt: str,
        response: str,
        db: Session,
        attachments: Optional[List[dict]] = None,
    ) -> Dict[str, Any]:
        """
        Standalone path: make a fresh Decision via the DecisionEngine (its own LLM
        call) and create the task. Retained for non-chat callers / tests. The chat
        hot path uses classify_action_from_result + create_task_from_decision
        instead, so it performs zero extra LLM calls.
        """
        decision_message = prompt
        if attachments:
            descriptors = []
            for att in attachments:
                name = att.get("name") or att.get("original_name") or "unknown"
                mime = att.get("type") or "application/octet-stream"
                size = att.get("size") or 0
                descriptors.append(f"- {name} ({mime}, {size} bytes)")
            decision_message = (
                f"{prompt}\n\n[Uploaded attachments — metadata only]\n"
                + "\n".join(descriptors)
            )

        decision = await DecisionEngine().decide(head, decision_message, db)
        task_info = await ChatService.create_task_from_decision(head, decision, prompt, db)
        task_info["media_intent"] = (
            decision.media_intent.value
            if isinstance(decision.media_intent, MediaIntent)
            else "none"
        )
        task_info["media_brief"] = decision.media_brief
        return task_info
```

In `backend/api/routes/chat.py`:

- Extend `ChatResponse`:

```python
class ChatResponse(BaseModel):
    response: str
    agent_id: str
    task_created: bool = False
    task_id: Optional[str] = None
    conversation_id: str
    context_compressed: bool = False
    raw_turn_count: int = 0
    estimated_tokens: int = 0
    media_intent: str = "none"
    media_brief: Optional[str] = None
```

- In the non-streaming `send_message` return (around lines 539-548), add:

```python
        media_intent=response.get("media_intent", "none"),
        media_brief=response.get("media_brief"),
```

- In `_stream_response` (line 723), pass attachments:

```python
        task_info = await ChatService.analyze_for_task(
            head, chat_msg.message, full_text, db, attachments=attachments
        )
```

- In both `complete` metadata dicts (lines 768-771), add:

```python
'media_intent': task_info.get('media_intent', 'none'),
'media_brief': task_info.get('media_brief'),
```

- In the persisted Head `ChatMessage.message_metadata` (lines 812-817), add:

```python
                        "media_intent": task_info.get("media_intent", "none"),
                        "media_brief": task_info.get("media_brief"),
```

In `backend/api/routes/websocket.py`, in the `message_end` `metadata` dict (lines 1100-1113), add:

```python
                                        "media_intent": response.get("media_intent", "none"),
                                        "media_brief": response.get("media_brief"),
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd backend && python -m pytest tests/unit/test_media_intent_api_exposure.py tests/unit/test_media_intent_chat_service.py tests/unit/test_media_intent_tool_schema.py tests/unit/test_media_intent_decision.py -v --no-cov
```
Expected: all selected tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/chat_service.py backend/api/routes/chat.py backend/api/routes/websocket.py backend/tests/unit/test_media_intent_api_exposure.py
git commit -m "feat(24.2.1): expose media intent through chat API metadata"
```

---

## Final Verification

- [ ] Run the focused media-intent + chat/decision regression unit suites:

```bash
cd backend && python -m pytest \
  tests/unit/test_media_intent_decision.py \
  tests/unit/test_media_intent_tool_schema.py \
  tests/unit/test_media_intent_chat_service.py \
  tests/unit/test_media_intent_api_exposure.py \
  tests/unit/test_chat_decide_tool.py \
  tests/unit/test_chat_classify.py \
  tests/unit/test_decision_engine.py \
  -v --no-cov
```
Expected: all PASS.

- [ ] Update `docs/documents/TODO.md` task `24.2.1` from `[ ]` to `[x]` with a short verification/commit note, and update the Section 24 dashboard counts if all other tasks remain unchanged.
