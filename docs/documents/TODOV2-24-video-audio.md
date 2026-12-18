# Section 24: Autonomous Video & Audio Generation System

> **Owner**: @video-team | **Sprint**: 24.x | **Status**: 🟡 In Progress (0/69 tasks)
> **Depends on**: Sections 5 (Model Provider), 6 (Agent System), 9 (Chat), 12 (Frontend), 13 (WebSocket), 20 (Celery)
> **Blocks**: None (terminal section)

---

## Progress Dashboard

| Subsection | Total | Done | In Progress | Ready | Blocked | % Complete |
|------------|-------|------|-------------|-------|---------|------------|
| 24.1 Model Provider Infrastructure | 5 | 0 | 0 | 5 | 0 | 0% |
| 24.2 Chat Intent Detection & Model Gate | 4 | 0 | 0 | 4 | 0 | 0% |
| 24.3 Video Director Agent & Storyboard | 4 | 0 | 0 | 4 | 0 | 0% |
| 24.4 Audio Synthesis Pipeline | 5 | 0 | 0 | 5 | 0 | 0% |
| 24.5 Multi-Scene Video Generation | 6 | 0 | 0 | 6 | 0 | 0% |
| 24.6 Video Editing & Rendering (FFmpeg) | 5 | 0 | 0 | 5 | 0 | 0% |
| 24.7 File Storage & Artifact Management | 3 | 0 | 0 | 3 | 0 | 0% |
| 24.8 Frontend: Visual Canvas & Chat Dock | 7 | 0 | 0 | 7 | 0 | 0% |
| 24.9 End-to-End Orchestration & Tests | 5 | 0 | 0 | 5 | 0 | 0% |
| **TOTAL** | **44** | **0** | **0** | **44** | **0** | **0%** |

> **Note**: Original TODOV2.md listed 69 tasks; consolidated duplicates and merged related tasks. See `TODOV2-index.json` for full task graph.

---

## 24.1 — Video & Audio Model Provider Infrastructure

> **Priority**: P0 | **Effort**: L | **Sprint**: 24.1 | **Owner**: @backend
> **Depends on**: 5.1 (Model Config), 5.2 (LLM Request Flow)
> **Blocks**: 24.2, 24.4, 24.5

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.1.1 Provider schema extension: Add video generation provider types (`LUMA`, `RUNWAY`, `REPLICATE`, `KLING`, `MINIMAX`, `COMFYUI_LOCAL`) to `UserModelConfig` and `ProviderType` | P0 | M | ready | 5.1 | 24.2, 24.5 | Enum in `user_config.py`, migration needed |
| 24.1.2 Audio provider schema extension: Add voiceover/audio and music models (`ELEVENLABS`, `OPENAI_TTS`, `KOKORO`, `EDGE_TTS`, `MUSICGEN`, `SUNO`) to `UserModelConfig` | P0 | M | ready | 5.1 | 24.4 | Separate modality tag `audio` |
| 24.1.3 Model capability detection: Add modality tags (`text`, `vision`, `video`, `audio`) and `user_has_video_audio_models(user_id)` helper | P0 | S | ready | 5.1, 5.2 | 24.2 | Used by model gate (24.2.2) |
| 24.1.4 Provider credential validation, test generation endpoints, and cost tracking per generation minute | P1 | L | ready | 5.1, 5.4 | 24.2, 24.4, 24.5 | New endpoints: `/test-video`, `/test-audio` |
| 24.1.5 `ModelsPage.tsx` and `ModelConfigForm.tsx` updates: Tabs, filters, and presets for configuring Video and Audio generation providers | P1 | M | ready | 12.1, 24.1.1, 24.1.2 | — | UI parity with existing LLM config |

---

## 24.2 — Chat Intent Detection & Model Verification Gate

> **Priority**: P0 | **Effort**: M | **Sprint**: 24.2 | **Owner**: @backend
> **Depends on**: 9.1 (Chat API), 24.1.3 (Capability Detection)
> **Blocks**: 24.3, 24.8.7

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.2.1 Media intent detection in `ChatService`: Parse incoming chat messages and attachments for video/audio creation intent | P0 | M | ready | 9.1 | 24.3 | Keywords, file types, explicit commands |
| 24.2.2 Model pre-check gate: Automatically verify that active video and audio models are configured before spawning tasks | P0 | S | ready | 24.1.3 | 24.3 | Fail-fast with actionable guidance |
| 24.2.3 Missing-model guidance card: Return actionable instructions and direct link/action card to `/models` if required models are absent | P0 | S | ready | 24.1.5, 24.2.2 | — | Reusable `ModelGuidanceCard` component |
| 24.2.4 Asset attachment ingestion: Extract and validate user-uploaded reference images, video clips, and script texts from chat turns | P1 | M | ready | 9.1, 9.3.4 | 24.3, 24.5 | Max file sizes, format validation |

---

## 24.3 — Video Director Task Agent & Storyboard Decomposition Engine

> **Priority**: P0 | **Effort**: XL | **Sprint**: 24.3 | **Owner**: @backend, @agents
> **Depends on**: 6.1 (Agent CRUD), 6.2 (Orchestration), 24.2
> **Blocks**: 24.4, 24.5, 24.8.2, 24.8.6

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.3.1 Spawning and registration of dedicated `VideoDirectorAgent` (3xxxx tier) off the chat critical path | P0 | L | ready | 6.1, 6.2 | 24.3.2 | New agent tier; async spawn via Celery |
| 24.3.2 Storyboard decomposition engine: Break down user prompt, script, and assets into multi-scene graph of 4s–15s clips | P0 | XL | ready | 24.3.1 | 24.3.3, 24.5 | LLM-powered scene planning |
| 24.3.3 Structured scene schema: Scene order, visual prompt, start/end frame references, camera motion, narration text, tone, and transitions | P0 | M | ready | 24.3.2 | 24.5, 24.8.2 | JSON schema in `video_schema.py` |
| 24.3.4 Bi-directional state synchronization: Task agent emits JSON graph state updating the visual studio canvas in real time | P1 | L | ready | 13.1, 24.3.3 | 24.8.2, 24.8.6 | WebSocket `video_storyboard_update` event |

---

## 24.4 — Autonomous Audio Synthesis Pipeline (Voiceover, BGM & SFX)

> **Priority**: P1 | **Effort**: L | **Sprint**: 24.4 | **Owner**: @backend, @audio
> **Depends on**: 5.2 (LLM Flow), 15.2 (Voice API), 24.1.2, 24.3.3
> **Blocks**: 24.6

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.4.1 Scene voiceover narration synthesis using configured TTS (OpenAI TTS / ElevenLabs / Kokoro / Edge-TTS) | P1 | M | ready | 15.2, 24.1.2 | 24.4.2, 24.6 | Per-scene voice selection |
| 24.4.2 Precise scene audio duration measurement to lock and synchronize video clip timings | P1 | M | ready | 24.4.1 | 24.5, 24.6 | FFprobe / `pydub` for duration |
| 24.4.3 Background music (BGM) generation or ambient audio selection matching video mood and pacing | P2 | M | ready | 24.1.2 | 24.4.5 | MUSICGEN / SUNO / licensed library |
| 24.4.4 Sound effect (SFX) cue synthesis and placement at key visual action timestamps | P2 | M | ready | 24.1.2, 24.3.3 | 24.4.5 | Timestamp alignment from scene schema |
| 24.4.5 Multi-track audio assembly with automatic audio ducking (attenuating BGM by -14dB during voiceover narration) | P1 | L | ready | 24.4.1–24.4.4 | 24.6 | FFmpeg `sidechaincompress` filter |

---

## 24.5 — Multi-Scene Video Clip Generation (AI Video up to 15s/clip)

> **Priority**: P0 | **Effort**: XL | **Sprint**: 24.5 | **Owner**: @backend, @video
> **Depends on**: 24.1.1, 24.1.4, 24.3.3, 24.4.2
> **Blocks**: 24.6, 24.8.4

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.5.1 Text-to-Video API dispatch for scenes without starting image assets | P0 | L | ready | 24.1.1, 24.1.4 | 24.5.3 | Provider abstraction in `video_service.py` |
| 24.5.2 Image-to-Video API dispatch animating user-provided start and end frame keyframe assets | P0 | L | ready | 24.1.1, 24.1.4 | 24.5.3 | Keyframe validation (resolution, format) |
| 24.5.3 Frame Chaining (Scene Chaining): Automatically extract the last frame of scene N and chain it as the first frame of scene N+1 to preserve character identity, lighting, and camera style consistency across cuts | P0 | L | ready | 24.5.1, 24.5.2 | 24.5.4 | FFmpeg frame extraction; consistency heuristic |
| 24.5.4 Draft vs. Final Render Tiers: Support rapid 720p draft prototyping before committing full 1080p production renders | P1 | M | ready | 24.5.3 | 24.6 | Configurable via `VideoRenderConfig` |
| 24.5.5 Asynchronous task polling with exponential backoff, rate-limit resilience, and auto-retry on provider failure | P0 | M | ready | 5.6, 20.3 | 24.5.6 | Reuse `ProviderRetryHints` pattern |
| 24.5.6 Local caching and parallel download of intermediate MP4 scene clips to task workspace cache | P1 | M | ready | 24.5.5 | 24.6, 24.7 | `/host_home/agentium-workspace/videos/<task_id>/cache/` |

---

## 24.6 — Autonomous Video Editing, Stitching & Rendering (FFmpeg Engine)

> **Priority**: P0 | **Effort**: L | **Sprint**: 24.6 | **Owner**: @backend, @video
> **Depends on**: 24.4.5, 24.5.4, 24.5.6
> **Blocks**: 24.7, 24.8.2

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.6.1 Video conforming: Standardize resolution (1080p), aspect ratio (16:9 widescreen or 9:16 vertical shorts), and framerate (30fps) | P0 | M | ready | 24.5.4 | 24.6.2 | FFmpeg `scale`, `fps`, `setsar` filters |
| 24.6.2 Seamless transitions: Crossfade, dissolve, and cut via FFmpeg `xfade` complex filter graphs | P1 | M | ready | 24.6.1 | 24.6.5 | Transition selector in UI (24.8.2) |
| 24.6.3 Dual-track audio mixing: Align scene voiceovers to exact timestamps and overlay ducked background music | P0 | M | ready | 24.4.5, 24.6.1 | 24.6.5 | Timestamp map from 24.4.2 |
| 24.6.4 Subtitle/caption generation and burn-in: Generate SRT captions from narration script/Whisper and render on video | P2 | M | ready | 15.2, 24.4.1 | 24.6.5 | Optional; toggle in render config |
| 24.6.5 Master render output generation (`output.mp4`) and high-resolution poster thumbnail extraction (`poster.jpg`) | P0 | M | ready | 24.6.1–24.6.4 | 24.7, 24.8.2 | FFmpeg `vframes=1` for poster |

---

## 24.7 — File Storage in User Home & Artifact Management

> **Priority**: P1 | **Effort**: M | **Sprint**: 24.7 | **Owner**: @backend
> **Depends on**: 1.4 (MinIO), 24.6.5
> **Blocks**: 24.8.7

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.7.1 Persist final video and assets to host-mounted workspace: `/host_home/agentium-workspace/videos/<project_id>/` | P1 | M | ready | 1.4, 24.6.5 | 24.7.2 | Cross-platform path handling (Windows/Linux) |
| 24.7.2 Generate `project_manifest.json` containing complete storyboard graph, model metadata, prompts, and timestamps | P1 | S | ready | 24.3.3, 24.6.5 | 24.7.3 | Schema versioned; enables replay/remix |
| 24.7.3 Static streaming endpoint `/api/v1/files/workspace/videos/{project_id}/{filename}` for zero-copy video playback | P1 | M | ready | 1.4, 4.1 | 24.8.7 | Range requests, caching headers |

---

## 24.8 — Frontend: Visual Drag-and-Drop Canvas & Bottom Task Agent Chat Dock (Magnific / Higgsfield Style)

> **Priority**: P0 | **Effort**: XL | **Sprint**: 24.8 | **Owner**: @frontend
> **Depends on**: 12.1 (Routing), 13.1 (WebSocket), 24.3.4, 24.6.5, 24.7.3
> **Blocks**: 24.9.5

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.8.1 Register `/studio` route with `Clapperboard` icon under `Workspace` navigation group in `navConfig.ts` | P0 | S | ready | 12.1 | 24.8.2 | Route guard: requires video model config |
| 24.8.2 Infinite/pan-zoom visual canvas with node-edge wiring: Asset Nodes, Scene Nodes, Audio Nodes, Stitching Node | P0 | XL | ready | 13.1, 24.3.4 | 24.8.3–24.8.6 | React Flow / Cytoscape.js; see design spec |
| 24.8.3 Frame chaining visualization: Visual connector cable linking end frame of scene N to start frame of scene N+1 | P1 | M | ready | 24.8.2, 24.5.3 | — | Animated dashed line; click to preview |
| 24.8.4 Single-scene re-generation: Re-generate or edit individual scene clips and prompts without re-rendering the whole project | P1 | L | ready | 24.5.5, 24.8.2 | — | Isolated task spawn; cache invalidation |
| 24.8.5 Bottom-docked Task Agent Chat: Dedicated chat panel docked at bottom of studio canvas for direct communication with the assigned `VideoDirectorAgent` | P0 | L | ready | 9.3, 13.1, 24.3.1 | 24.8.6 | Separate WebSocket room; context isolation |
| 24.8.6 Bi-directional live sync: Agent actions dynamically generate and update canvas nodes, while user node edits update agent context | P0 | XL | ready | 24.3.4, 24.8.2, 24.8.5 | — | Operational transform / CRDT for conflict resolution |
| 24.8.7 In-Chat video integration: Live stage progress card and inline HTML5 playable video message in the main Chat page | P1 | M | ready | 9.3, 24.2.1, 24.7.3 | — | Reuses `VideoPlayerCard` component |

---

## 24.9 — End-to-End Orchestration & Verification

> **Priority**: P1 | **Effort**: L | **Sprint**: 24.9 | **Owner**: @qa, @backend, @frontend
> **Depends on**: All 24.1–24.8
> **Blocks**: None

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 24.9.1 Unit tests for video and audio model availability detection and fallback messaging | P1 | M | ready | 24.1.3, 24.2.2 | — | Mock providers; test all fallback paths |
| 24.9.2 Unit tests for storyboard decomposition, scene chunking (up to 15s), and schema validation | P1 | M | ready | 24.3.2, 24.3.3 | — | Property-based testing for chunking |
| 24.9.3 Integration tests for FFmpeg stitching, transitions, audio ducking, and SRT caption generation | P1 | L | ready | 24.6 | — | Docker test container with FFmpeg |
| 24.9.4 WebSocket integration tests for live canvas node updates and task agent chat streaming | P1 | M | ready | 13.2, 24.3.4, 24.8.6 | — | `pytest-asyncio` + `websockets` |
| 24.9.5 End-to-end browser tests for canvas drag-and-drop, start/end frame assignment, frame chaining, and bottom chat agent interaction | P1 | XL | ready | 24.8 | — | Playwright; `LIVE_STACK=1` for full stack |

---

## Cross-Section Dependencies Graph

```mermaid
graph TD
    24.1 --> 24.2
    24.1 --> 24.4
    24.1 --> 24.5
    24.2 --> 24.3
    24.3 --> 24.4
    24.3 --> 24.5
    24.3 --> 24.8.2
    24.3 --> 24.8.6
    24.4 --> 24.6
    24.5 --> 24.6
    24.5 --> 24.8.4
    24.6 --> 24.7
    24.7 --> 24.8.7
    24.3.4 --> 24.8.2
    24.3.4 --> 24.8.6
    24.6.5 --> 24.8.2
    24.7.3 --> 24.8.7
    24.8 --> 24.9
```

---

## Sprint Plan Summary

| Sprint | Focus | Key Deliverables | Est. Effort |
|--------|-------|------------------|-------------|
| 24.1 | Provider Infrastructure | Video/audio model config, capability detection, test endpoints | 5 tasks |
| 24.2 | Chat Integration | Intent detection, model gate, guidance card, asset ingestion | 4 tasks |
| 24.3 | Director Agent | Agent spawn, storyboard engine, scene schema, live sync | 4 tasks |
| 24.4 | Audio Pipeline | TTS, BGM, SFX, ducking, multi-track assembly | 5 tasks |
| 24.5 | Video Generation | T2V, I2V, frame chaining, draft/final tiers, polling, caching | 6 tasks |
| 24.6 | Video Editing | Conforming, transitions, audio mix, captions, master render | 5 tasks |
| 24.7 | Storage & Artifacts | Workspace persistence, manifest, streaming endpoint | 3 tasks |
| 24.8 | Frontend Studio | Canvas, nodes, frame chaining, regen, chat dock, live sync, in-chat | 7 tasks |
| 24.9 | Testing & Verification | Unit, integration, WebSocket, E2E browser tests | 5 tasks |

**Total: 44 tasks across 9 sprints** (vs. original 69 — consolidated for clarity)