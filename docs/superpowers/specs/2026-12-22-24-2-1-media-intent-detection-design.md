# 24.2.1 — Media Intent Detection in ChatService

> **Date**: 2026-12-22
> **Status**: Approved design
> **Task**: `24.2.1` `[P0 · M · @backend]` — Classify incoming chat prompts and uploaded attachments for video/audio creation intent without interfering with the `GovernanceCommandService` fast-path.
> **Depends on**: `9.1`
> **Blocks**: `24.3` (and supplies the classification contract consumed by `24.2.2`, `24.2.3`, `24.2.5`)

## Goal

Detect when a Sovereign chat turn requests creation of video and/or audio media, and expose that classification to downstream pre-flight gates (`24.2.2` model check, `24.2.5` cost confirmation) and the video pipeline (`24.3`). Classification reuses the existing task-intent mechanism — the Head's `decide` tool call in the same LLM turn — so it adds no extra LLM round-trip, no extra provider dependency, and cannot interfere with the deterministic governance fast-path.

## Non-goals

- No deterministic keyword/MIME heuristic classifier. If the `decide` tool omits `media_intent`, it defaults to `none`; if the model emits no `decide` call, the existing `DecisionEngine.decide()` fallback runs with the updated schema.
- No model/capability gate, guidance card, cost confirmation card, or director-agent dispatch in this task (`24.2.2`, `24.2.3`, `24.2.5`, `24.3`).
- No changes to `GovernanceCommandService` detection or execution semantics.

## Design

### 1. Intent data contract

Extend `backend/services/decision_engine.py`:

- Add `MediaIntent(str, Enum)`:
  - `NONE = "none"`
  - `VIDEO = "video"`
  - `AUDIO = "audio"`
  - `BOTH = "both"`
- Extend `Decision` dataclass:
  - `media_intent: MediaIntent = MediaIntent.NONE`
  - `media_brief: Optional[str] = None` — short description of the requested creation (e.g. `"30s product ad with voiceover"`).

`media_intent` is orthogonal to `Decision.action`. A video request still uses the existing delegation actions (`create_task`, `dispatch_task`, etc.); media intent is additional classification metadata. Downstream gates (`24.2.2`, `24.2.5`) will inspect `decision.media_intent` before spawning work.

### 2. Tool schema and prompt guidance

- `backend/core/tool_registry.py` (`_decide_tool` + `self.register_tool("decide", ...)`):
  - Accept `media_intent=None` and `media_brief=None` in `_decide_tool`.
  - Add `media_intent` (string, enum `["none", "video", "audio", "both"]`, optional) and `media_brief` (string, optional) to the registered parameter schema with descriptions.
- `backend/core/llm_client.py`:
  - Add the same two properties to `LLMClient.DECISION_TOOL` (keep them out of `required` for backward compatibility with existing payloads).
  - Update the `LLMClient.decide()` system prompt: request `media_intent` = `video`/`audio`/`both` only when the user asks to **create/generate** video or audio (including from uploaded attachments such as images/scripts); use `none` for analysis, editing, transcription, or unrelated requests; set `media_brief` with a brief goal when media intent is not `none`.
- `ChatService.process_message` full prompt (`backend/services/chat_service.py`): add a short MEDIA INTENT instruction alongside the existing GOVERNANCE & DELEGATION PROTOCOL. It must not override the delegation rule or the `GovernanceCommandService` fast-path.

### 3. Parsing and fallbacks

- `DecisionEngine._parse` reads `media_intent` and `media_brief` from the `decide` tool arguments. Unknown/missing values normalize to `MediaIntent.NONE`; `media_brief` is stripped and `None` when empty.
- Existing low-confidence and LLM-error fallbacks in `DecisionEngine.decide()` return `media_intent=MediaIntent.NONE` (a low-confidence classification must not trigger media spend).
- `ChatService.classify_action_from_result` parses media fields automatically because it delegates to `DecisionEngine._parse`.

### 4. ChatService flow

In `ChatService.process_message`:

1. `GovernanceCommandService.detect_command(message)` remains first and unchanged; a governance command still executes and returns immediately, before any provider/LLM call or media classification.
2. After the LLM turn, `classify_action_from_result(result)` yields a `Decision` containing `media_intent` and `media_brief`.
3. When the model omitted the `decide` call, the existing `DecisionEngine().decide(head, message, db)` fallback runs with the updated schema and yields the same fields.
4. `process_message` returns `"media_intent": decision.media_intent.value` and `"media_brief": decision.media_brief` at the top level of its result dict.
5. `_media_and_persist_background` accepts the media fields and stores them in the Head turn's `ChatMessage.message_metadata` alongside `agent_id`, `model`, and `media_urls`.

No new `attachments` parameter is added to `process_message`: both chat adapters already enrich the message with attachment descriptors (`_build_enriched_message` → `file_processor.build_file_context_for_ai`), so the Head sees attachment name/MIME/size when deciding media intent.

### 5. REST streaming path (`analyze_for_task`)

`backend/api/routes/chat.py:_stream_response` uses `provider.stream_generate` + `ChatService.analyze_for_task` instead of `process_message`:

- Add `attachments: Optional[List[dict]] = None` to `ChatService.analyze_for_task`.
- When attachments are supplied, append a lightweight descriptor block (filename, MIME, size — never `extracted_text`) to the message passed to `DecisionEngine().decide`, preserving the existing guard against false-positive task creation from extracted document text.
- `analyze_for_task` merges `media_intent` and `media_brief` into the dict returned by `create_task_from_decision`.
- `_stream_response` passes `attachments` to `analyze_for_task` and forwards `media_intent` / `media_brief` in its SSE `complete` metadata.

### 6. API exposure

- WebSocket `message_end` metadata (`backend/api/routes/websocket.py`) forwards `media_intent` and `media_brief` from the `process_message` response.
- REST non-streaming `ChatResponse` (`backend/api/routes/chat.py`) gains optional `media_intent: str = "none"` and `media_brief: Optional[str] = None`.
- REST streaming `complete` metadata carries the same fields.
- Persisted `ChatMessage.message_metadata` retains them for history reload and downstream UI (`24.2.3`, `24.8.7`).

### 7. Error handling

- Malformed or unknown `media_intent` values in tool arguments are treated as `none`; malformed `media_brief` is ignored.
- If `DecisionEngine.decide` fails (provider error or timeout), the existing `REPLY` fallback applies with `media_intent=none`.
- Media classification never raises into the chat path; it is derived from data already produced by the existing decision flow.

## Files affected

- `backend/services/decision_engine.py` — `MediaIntent`, `Decision` fields, `_parse` normalization, fallback defaults.
- `backend/core/tool_registry.py` — `decide` tool signature and schema.
- `backend/core/llm_client.py` — `DECISION_TOOL` schema and `decide()` prompt guidance.
- `backend/services/chat_service.py` — prompt guidance, result exposure, background metadata persistence, `analyze_for_task`.
- `backend/api/routes/chat.py` — `ChatResponse` fields, streaming descriptor forwarding and `complete` metadata.
- `backend/api/routes/websocket.py` — `message_end` metadata forwarding.
- Tests (unit): `decide` schema assertions, `_parse` and fallback behavior, `classify_action_from_result` media fields, `process_message` exposure and governance fast-path precedence, `analyze_for_task` attachment descriptors, metadata/response forwarding.

## Testing strategy

All tests are unit-level with no network/provider calls:

1. ToolRegistry `decide` tool and `LLMClient.DECISION_TOOL` expose optional `media_intent` (enum) and `media_brief`.
2. `DecisionEngine._parse` parses `video`/`audio`/`both`/`none`, normalizes invalid/empty values to `none`, preserves `media_brief`, and legacy payloads without media fields yield `none`.
3. Low-confidence and LLM-error fallbacks yield `media_intent=none`.
4. `ChatService.classify_action_from_result` extracts media fields from the `decide` call.
5. `process_message` returns `media_intent`/`media_brief` from the same-turn decide call and from the `DecisionEngine` fallback; a governance command message still short-circuits via `GovernanceCommandService` and never reaches LLM/media classification.
6. `analyze_for_task` returns media fields and includes attachment descriptors (name/MIME/size) in the decision message without extracted text.
7. Existing chat/decision test suites remain green.
