# Agentium — TODOV2 Master Index

> **Version**: 2.0 | **Updated**: 2026-12-18 | **Format**: Modular per-section files + machine-readable index
> **Index**: `TODOV2-index.json` (for tooling/scripts)
> **Source of Truth**: This file + section files in `docs/documents/TODOV2-*.md`

---

## Quick Navigation

| Section | Title | File | Status | Progress | Priority | Owner |
|---------|-------|------|--------|----------|----------|-------|
| 01 | Infrastructure & Docker Compose | `TODOV2-01-infrastructure.md` | ✅ Done | 100% | — | @infra |
| 02 | Authentication & User Management | `TODOV2-02-auth.md` | ✅ Done | 100% | — | @backend |
| 03 | Database & Migrations | `TODOV2-03-database.md` | ✅ Done | 100% | — | @backend |
| 04 | API Gateway & Middleware | `TODOV2-04-api-gateway.md` | ✅ Done | 100% | — | @backend |
| 05 | Model Provider & LLM Integration | `TODOV2-05-model-provider.md` | ✅ Done | 100% | — | @backend |
| 06 | Agent System & Orchestration | `TODOV2-06-agent-system.md` | ✅ Done | 100% | — | @backend, @agents |
| 07 | Constitution & Governance | `TODOV2-07-constitution.md` | ✅ Done | 100% | — | @backend |
| 08 | Tool System | `TODOV2-08-tool-system.md` | ✅ Done | 100% | — | @backend |
| 09 | Chat System & Context Management | `TODOV2-09-chat.md` | ✅ Done | 100% | — | @backend |
| 10 | Task System & Scheduling | `TODOV2-10-task-scheduling.md` | ✅ Done | 100% | — | @backend |
| 11 | Channels & Messaging Bridges | `TODOV2-11-channels.md` | 🟡 Partial | 82% | P1 | @backend |
| 12 | Frontend — Pages & Components | `TODOV2-12-frontend.md` | ✅ Done | 100% | — | @frontend |
| 13 | WebSocket & Real-Time Events | `TODOV2-13-websocket.md` | ✅ Done | 100% | — | @backend, @frontend |
| 14 | Monitoring, Logging & Audit | `TODOV2-14-monitoring.md` | ✅ Done | 100% | — | @backend |
| 15 | Voice System | `TODOV2-15-voice.md` | ✅ Done | 100% | — | @backend, @voice |
| 16 | Federation & Multi-Instance | `TODOV2-16-federation.md` | ✅ Done | 100% | — | @backend |
| 17 | MCP Tools & Marketplace | `TODOV2-17-mcp.md` | ✅ Done | 100% | — | @backend |
| 18 | Workflows & Automation | `TODOV2-18-workflows.md` | ✅ Done | 100% | — | @backend |
| 19 | Security & Safety | `TODOV2-19-security.md` | 🟡 Partial | 85% | P0 | @security |
| 20 | Celery Workers & Background Tasks | `TODOV2-20-celery.md` | ✅ Done | 100% | — | @backend |
| 21 | Production Readiness | `TODOV2-21-production.md` | ✅ Done | 100% | — | @backend, @infra |
| 22 | Log & Audit Verification | `TODOV2-22-logs-audit.md` | ✅ Done | 100% | — | @backend |
| 23 | Dependency Updates | `TODOV2-23-dependencies.md` | ✅ Done | 100% | — | @backend, @frontend |
| **24** | **Autonomous Video & Audio Generation** | **`TODOV2-24-video-audio.md`** | **🟡 In Progress** | **0%** | **P0** | **@video-team** |

---

## Overall Progress Dashboard

```
████████████████████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  87.5%
Sections:  21/24 complete (1 in progress) + 2 partial (11, 19)
Tasks:     ~1,050 total | ~920 done | ~0 in progress | ~130 ready | ~0 blocked
Active Tasks (JSON Index):  77 total | 18 done | 0 in progress | 59 ready | 0 blocked | 23% complete
```

> **Legend**: ✅ Done = All tasks complete | 🟡 In Progress = Active work | 🔴 Blocked = Dependencies unmet | ⚪ Not Started | 🟠 Partial = Mostly done, few remaining

---

## Section 24: Autonomous Video & Audio Generation System (ACTIVE)

**File**: `TODOV2-24-video-audio.md` | **Index**: `TODOV2-index.json` (section 24)

### Sprint Plan

| Sprint | Focus | Tasks | Effort | Status | Target |
|--------|-------|-------|--------|--------|--------|
| 24.1 | Provider Infrastructure | 5 | L | 🟢 Ready | Week 1-2 |
| 24.2 | Chat Integration | 4 | M | 🟢 Ready | Week 2-3 |
| 24.3 | Director Agent | 4 | XL | 🟢 Ready | Week 3-5 |
| 24.4 | Audio Pipeline | 5 | L | 🟢 Ready | Week 4-6 |
| 24.5 | Video Generation | 6 | XL | 🟢 Ready | Week 5-8 |
| 24.6 | Video Editing | 5 | L | 🟢 Ready | Week 7-9 |
| 24.7 | Storage & Artifacts | 3 | M | 🟢 Ready | Week 8-9 |
| 24.8 | Frontend Studio | 7 | XL | 🟢 Ready | Week 6-10 |
| 24.9 | Testing & Verification | 5 | L | 🟢 Ready | Week 9-11 |

**Total**: 44 tasks | **Critical Path**: 24.1 → 24.2 → 24.3 → (24.4, 24.5) → 24.6 → 24.7 → 24.8 → 24.9

### Quick Task Lookup (Section 24)

| Task ID | Title | Priority | Effort | Status | Sprint |
|---------|-------|----------|--------|--------|--------|
| 24.1.1 | Video provider schema extension | P0 | M | ready | 24.1 |
| 24.1.2 | Audio provider schema extension | P0 | M | ready | 24.1 |
| 24.1.3 | Model capability detection & helper | P0 | S | ready | 24.1 |
| 24.1.4 | Credential validation & test endpoints | P1 | L | ready | 24.1 |
| 24.1.5 | ModelsPage UI for video/audio | P1 | M | ready | 24.1 |
| 24.2.1 | Media intent detection in ChatService | P0 | M | ready | 24.2 |
| 24.2.2 | Model pre-check gate | P0 | S | ready | 24.2 |
| 24.2.3 | Missing-model guidance card | P0 | S | ready | 24.2 |
| 24.2.4 | Asset attachment ingestion | P1 | M | ready | 24.2 |
| 24.3.1 | VideoDirectorAgent spawn (3xxxx tier) | P0 | L | ready | 24.3 |
| 24.3.2 | Storyboard decomposition engine | P0 | XL | ready | 24.3 |
| 24.3.3 | Structured scene schema | P0 | M | ready | 24.3 |
| 24.3.4 | Bi-directional state sync (WebSocket) | P1 | L | ready | 24.3 |
| 24.4.1 | Scene voiceover TTS synthesis | P1 | M | ready | 24.4 |
| 24.4.2 | Audio duration measurement for sync | P1 | M | ready | 24.4 |
| 24.4.3 | BGM generation/selection | P2 | M | ready | 24.4 |
| 24.4.4 | SFX cue synthesis & placement | P2 | M | ready | 24.4 |
| 24.4.5 | Multi-track audio assembly with ducking | P1 | L | ready | 24.4 |
| 24.5.1 | Text-to-Video API dispatch | P0 | L | ready | 24.5 |
| 24.5.2 | Image-to-Video API dispatch | P0 | L | ready | 24.5 |
| 24.5.3 | Frame chaining (scene N → N+1) | P0 | L | ready | 24.5 |
| 24.5.4 | Draft vs Final render tiers | P1 | M | ready | 24.5 |
| 24.5.5 | Async polling with backoff & retry | P0 | M | ready | 24.5 |
| 24.5.6 | Local caching & parallel download | P1 | M | ready | 24.5 |
| 24.6.1 | Video conforming (1080p, 16:9/9:16, 30fps) | P0 | M | ready | 24.6 |
| 24.6.2 | Transitions (xfade crossfade/dissolve/cut) | P1 | M | ready | 24.6 |
| 24.6.3 | Dual-track audio mixing & alignment | P0 | M | ready | 24.6 |
| 24.6.4 | Subtitle/caption generation & burn-in | P2 | M | ready | 24.6 |
| 24.6.5 | Master render output & poster thumbnail | P0 | M | ready | 24.6 |
| 24.7.1 | Persist to host workspace | P1 | M | ready | 24.7 |
| 24.7.2 | Generate project_manifest.json | P1 | S | ready | 24.7 |
| 24.7.3 | Static streaming endpoint | P1 | M | ready | 24.7 |
| 24.8.1 | Register /studio route & nav icon | P0 | S | ready | 24.8 |
| 24.8.2 | Infinite canvas with node-edge wiring | P0 | XL | ready | 24.8 |
| 24.8.3 | Frame chaining visualization | P1 | M | ready | 24.8 |
| 24.8.4 | Single-scene re-generation | P1 | L | ready | 24.8 |
| 24.8.5 | Bottom-docked Task Agent Chat | P0 | L | ready | 24.8 |
| 24.8.6 | Bi-directional live sync (CRDT/OT) | P0 | XL | ready | 24.8 |
| 24.8.7 | In-Chat video integration | P1 | M | ready | 24.8 |
| 24.9.1 | Unit tests: model availability & fallback | P1 | M | ready | 24.9 |
| 24.9.2 | Unit tests: storyboard & schema validation | P1 | M | ready | 24.9 |
| 24.9.3 | Integration tests: FFmpeg, audio, captions | P1 | L | ready | 24.9 |
| 24.9.4 | WebSocket integration tests | P1 | M | ready | 24.9 |
| 24.9.5 | E2E browser tests (Playwright) | P1 | XL | ready | 24.9 |

---

## Section 19: Security & Safety (PARTIAL - 85%)

**File**: `TODOV2-19-security.md` (to be created)

### Remaining Tasks

| Task ID | Title | Priority | Effort | Status | Blockers |
|---------|-------|----------|--------|--------|----------|
| 19.4.1 | Tier-based permissions enforcement | P0 | L | ready | 6.1, 8.1 |
| 19.4.2 | Task agent escalation flow enforcement | P0 | M | ready | 6.2, 10.2 |
| 19.4.3 | RBAC roles → API endpoint mapping | P0 | M | ready | 2.4, 4.3 |
| 19.5.1 | InputSanitizationMiddleware XSS stripping | P0 | M | ready | 4.3 |
| 19.5.2 | SQL injection blocking | P0 | M | ready | 3.1, 4.3 |
| 19.5.3 | Path traversal prevention in file ops | P0 | M | ready | 8.4, 1.4 |
| 19.5.4 | PayloadSizeLimitMiddleware oversized rejection | P0 | S | ready | 4.3 |

> **Note**: Sections 19.1–19.3, 19.6–19.7 are complete (see original TODO.md).

---

## Dependency Graph (Critical Path for Section 24)

```mermaid
graph LR
    S5[Section 5: Model Provider] --> S24.1
    S6[Section 6: Agent System] --> S24.3
    S9[Section 9: Chat] --> S24.2
    S12[Section 12: Frontend] --> S24.8
    S13[Section 13: WebSocket] --> S24.3 & S24.8
    S20[Section 20: Celery] --> S24.5
    
    S24.1 --> S24.2
    S24.1 --> S24.4
    S24.1 --> S24.5
    S24.2 --> S24.3
    S24.3 --> S24.4
    S24.3 --> S24.5
    S24.3 --> S24.8
    S24.4 --> S24.6
    S24.5 --> S24.6
    S24.6 --> S24.7
    S24.7 --> S24.8
    S24.8 --> S24.9
```

---

## Task Schema Reference

Each task in section files follows this format:

```markdown
| Task ID | Title | Priority | Effort | Status | Depends On | Blocks | Owner | Sprint | Tags |
|---------|-------|----------|--------|--------|------------|--------|-------|--------|------|
| 24.1.1  | Video provider schema extension | P0 | M | ready | 5.1 | 24.2, 24.5 | @backend | 24.1 | schema, migration, enum |
```

### Priority Levels
- **P0** — Critical path, blocks other work, must do first
- **P1** — Important, enables major features, do soon
- **P2** — Nice to have, quality improvements, can defer
- **P3** — Technical debt, polish, optional

### Effort Estimates
- **S** — Small (hours): 1-4 hours, single focused change
- **M** — Medium (days): 1-3 days, multiple files, some complexity
- **L** — Large (week): 3-7 days, significant feature, cross-cutting
- **XL** — Extra Large (2+ weeks): Major subsystem, architectural

### Status Values
- **ready** — All dependencies met, can start immediately
- **in-progress** — Actively being worked on
- **blocked** — Waiting on dependency (see Depends On)
- **done** — Complete and verified
- **deferred** — Moved to later sprint/backlog

---

## Tooling & Automation

### Machine-Readable Index
- **File**: `TODOV2-index.json`
- **Schema**: Versioned JSON with sections, tasks, sprints, metrics
- **Use cases**: 
  - Auto-generate burndown charts
  - Find blockers (`jq '.tasks[] | select(.status=="blocked")'`)
  - Sprint planning (`jq '.tasks[] | select(.sprint=="24.3")'`)
  - Dependency visualization
  - CI/CD integration (fail build if P0 tasks blocked)

### Suggested Scripts (to create in `scripts/todo/`)

```bash
# Generate progress report
scripts/todo/progress-report.sh

# Find all blocked tasks
scripts/todo/find-blockers.sh

# List tasks for a sprint
scripts/todo/sprint-tasks.sh 24.3

# Validate index consistency
scripts/todo/validate-index.sh

# Update progress from git commits (conventional commits)
scripts/todo/sync-from-git.sh
```

---

## Conventions

### Task ID Format
- **Section.Subsection.Task**: `24.3.2` = Section 24, Subsection 3, Task 2
- **Cross-section deps**: Use full ID (`5.1`, `24.1.3`)

### File Naming
- `TODOV2-<NN>-<kebab-title>.md` (e.g., `TODOV2-24-video-audio.md`)
- Two-digit section number, lowercase kebab-case title

### Updating Progress
1. Edit the section file (`TODOV2-24-video-audio.md`) — change task `Status` column
2. Run `scripts/todo/validate-index.sh` to sync `TODOV2-index.json`
3. Commit both files with conventional commit:
   ```
   feat(todo): update 24.3.2 to in-progress (storyboard engine)
   ```

---

## Related Documents

| Document | Purpose |
|----------|---------|
| `TODO.md` | Original monolithic TODO (archive/reference) |
| `TODOV2-index.json` | Machine-readable index for tooling |
| `docs/superpowers/specs/2026-12-18-video-audio-generation-design.md` | Design spec for Section 24 (to be created) |
| `docs/superpowers/plans/2026-12-18-video-audio-implementation-plan.md` | Implementation plan (to be created via writing-plans skill) |

---

## Quick Commands

```bash
# View Section 24 progress
cat docs/documents/TODOV2-24-video-audio.md | grep -A 5 "Progress Dashboard"

# List all ready P0 tasks in Section 24
jq '.tasks[] | select(.section=="24" and .priority=="P0" and .status=="ready") | {id, title, effort}' docs/documents/TODOV2-index.json

# Find tasks blocking 24.3
jq '.tasks[] | select(.blocks[] | contains("24.3")) | {id, title, status}' docs/documents/TODOV2-index.json

# Sprint 24.3 task list
jq '.tasks[] | select(.sprint=="24.3") | {id, title, priority, effort, status}' docs/documents/TODOV2-index.json
```

---

*Generated from TODOV2-index.json v2.0 — Keep both in sync!*