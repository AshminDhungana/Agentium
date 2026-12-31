# Extended Reasoning Routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make extended reasoning correct across every provider and every model call site, then route reasoning effort per task so simple/routine work runs cheap/fast while hard tasks get deep reasoning within the user's configured effort ceiling.

**Architecture:** A new pure module `backend/services/reasoning_policy.py` owns effort levels, task profiles, task heuristics, and a provider/model capability registry. It returns a `ThinkingPlan` (provider payload, disable semantics, sampling rules, minimum output-token headroom). `model_provider.py` consumes the plan for every `generate`, `stream_generate`, and `generate_with_tools` call. A per-call `thinking_effort` argument flows `LLMClient` → `ModelService` → provider; the configured `UserModelConfig.effort` is the user's ceiling and the call-site/task profile selects within it. Existing broken critic/planner/deep-think call sites are repaired and switched to the same provider path and policy.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy, OpenAI/Anthropic SDKs, pytest/pytest-asyncio, unittest.mock, React/TypeScript frontend.

**Spec/audit source:** Audit report delivered in conversation on 2026-12-31 (provider docs verified 2026-12-31: Anthropic adaptive/effort, OpenAI reasoning, Gemini OpenAI compatibility/thinking, DeepSeek thinking mode, Moonshot Kimi thinking models).

## Global Constraints

- Do not touch the pre-existing working-tree changes (`docs/documents/TODO.md`, deleted old plan/spec files). Stage only files created/modified by this plan.
- `UserModelConfig.effort` remains the per-config **ceiling** and default (`none` disables native reasoning). No new DB column is required; `effort` is `String(16)` and already stores values. No Alembic migration is needed for this plan.
- `none` means "off" where the provider supports disabling. Where the provider cannot disable reasoning (e.g., Gemini 3/4, Kimi K3, some OpenAI reasoning models), clamp to the lowest supported level instead of sending an invalid value.
- Never emit `max` where unsupported; never emit `xhigh` to a model that only supports `high`; never send legacy Anthropic `budget_tokens` to adaptive models.
- Preserve provider-specific reasoning state across tool turns (`reasoning_content` for DeepSeek/Moonshot/OpenAI-compatible; raw Anthropic content blocks for Anthropic).
- `thinking_effort` is optional everywhere; omitting it preserves existing behavior (uses config ceiling).
- Run backend tests from the `backend/` directory (`backend/pytest.ini` sets `pythonpath = .`). Run frontend typecheck from `frontend/`.
- Existing unrelated tests do not need to be modified except where they assert the old/stale thinking payload shapes.

---

### Task 1: Reasoning policy and capability registry

**Files:**
- Create: `backend/services/reasoning_policy.py`
- Test: `backend/tests/unit/test_reasoning_policy.py`

**Interfaces:**
- Produces:
  - `EFFORT_ORDER`, `VALID_EFFORTS`
  - `TASK_EFFORT: dict[str, str]`
  - `normalize_effort(value) -> str`
  - `cap_effort(config_effort, requested_effort) -> str`
  - `get_thinking_capability(provider, model) -> Optional[ThinkingCapability]`
  - `build_thinking_plan(provider, model, config_effort, requested_effort=None) -> ThinkingPlan`
  - `effort_for_task(task) -> str`
  - `is_thinking_supported(provider, model) -> bool`
- Consumes: nothing (pure module, stdlib only).

- [ ] **Step 1: Write failing tests** in `backend/tests/unit/test_reasoning_policy.py`:

```python
import pytest
from backend.services.reasoning_policy import (
    VALID_EFFORTS,
    build_thinking_plan,
    cap_effort,
    effort_for_task,
    get_thinking_capability,
    is_thinking_supported,
    normalize_effort,
)


def test_effort_levels_include_minimal_and_max():
    assert {"none", "minimal", "low", "medium", "high", "xhigh", "max"} <= VALID_EFFORTS


def test_normalize_rejects_unknown_values_safely():
    assert normalize_effort("HIGH") == "high"
    assert normalize_effort("banana") == "none"
    assert normalize_effort(None) == "none"


def test_config_effort_is_a_ceiling():
    assert cap_effort("high", "low") == "low"
    assert cap_effort("high", "xhigh") == "high"
    assert cap_effort("none", "high") == "none"
    assert cap_effort("medium", None) == "medium"


def test_anthropic_adaptive_models_and_disable():
    for model in ("claude-opus-4-8", "claude-opus-5-6", "claude-sonnet-5-6",
                  "claude-haiku-5-5", "claude-fable-5-2", "claude-mythos-5-2"):
        assert get_thinking_capability("ANTHROPIC", model).family == "anthropic_adaptive"
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-8", "high", "none")
    assert plan.active is False
    assert plan.kwargs == {"extra_body": {"thinking": {"type": "disabled"}}}
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-8", "high", "xhigh")
    assert plan.active is True
    assert plan.kwargs["extra_body"]["thinking"] == {"type": "adaptive"}
    assert plan.kwargs["extra_body"]["output_config"] == {"effort": "xhigh"}


def test_anthropic_46_clamps_xhigh_to_high_and_supports_max():
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-6", "high", "xhigh")
    assert plan.kwargs["extra_body"]["output_config"] == {"effort": "high"}
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-6", "xhigh", "max")
    assert plan.kwargs["extra_body"]["output_config"] == {"effort": "max"}


def test_anthropic_legacy_uses_budget_and_temperature():
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-5", "high", "high")
    assert plan.kwargs["thinking"] == {"type": "enabled", "budget_tokens": 16000}
    assert plan.sampling == "temperature_one"


def test_openai_gpt6_and_o_series_clamp_levels():
    plan = build_thinking_plan("OPENAI", "gpt-6.3-astra", "high", "max")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "xhigh"}}
    assert plan.sampling == "strip"
    # none cannot disable gpt-6 -> minimum supported low
    plan = build_thinking_plan("OPENAI", "gpt-6.3-astra", "none", "none")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "low"}}
    # o-series does not support xhigh/minimal
    plan = build_thinking_plan("OPENAI", "o4-mini", "high", "xhigh")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "high"}}


def test_gemini_uses_reasoning_effort_and_disable_semantics():
    plan = build_thinking_plan("GEMINI", "gemini-2.5-pro", "high", "none")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "none"}}
    plan = build_thinking_plan("GEMINI", "gemini-2.5-pro", "high", "high")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "high"}}
    # Gemini 3/4 cannot disable; clamp to lowest supported
    plan = build_thinking_plan("GEMINI", "gemini-4-carbon", "high", "none")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "low"}}
    # xhigh unsupported on Gemini 3 Flash -> high
    plan = build_thinking_plan("GEMINI", "gemini-3-flash", "high", "xhigh")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "high"}}
    # helium supports minimal + xhigh
    plan = build_thinking_plan("GEMINI", "gemini-helium", "xhigh", "xhigh")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "xhigh"}}


def test_deepseek_disable_and_effort_mapping():
    plan = build_thinking_plan("DEEPSEEK", "deepseek-v4-pro", "high", "none")
    assert plan.kwargs == {"extra_body": {"thinking": {"type": "disabled"}}}
    plan = build_thinking_plan("DEEPSEEK", "deepseek-v4-pro", "high", "medium")
    assert plan.kwargs == {"extra_body": {
        "thinking": {"type": "enabled"}, "reasoning_effort": "high"}}
    plan = build_thinking_plan("DEEPSEEK", "deepseek-v4-pro", "max", "max")
    assert plan.kwargs == {"extra_body": {
        "thinking": {"type": "enabled"}, "reasoning_effort": "max"}}
    assert plan.sampling == "strip"


def test_moonshot_k3_never_sends_thinking_param_and_clamps():
    plan = build_thinking_plan("MOONSHOT", "kimi-k3.2-flash", "high", "low")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "low"}}
    assert "thinking" not in plan.kwargs["extra_body"]
    plan = build_thinking_plan("MOONSHOT", "kimi-k3", "high", "xhigh")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "high"}}
    plan = build_thinking_plan("MOONSHOT", "kimi-k3", "high", "none")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "low"}}


def test_non_reasoning_models_are_noop():
    assert is_thinking_supported("OPENAI", "gpt-4o") is False
    assert build_thinking_plan("OPENAI", "gpt-4o", "high", "high").kwargs == {}
    assert build_thinking_plan("COHERE", "command-r", "high", "high").kwargs == {}


def test_effort_for_task_uses_type_and_complexity():
    class T:
        def __init__(self, task_type, score=None):
            self.task_type = task_type
            self.complexity_score = score
    assert effort_for_task(T("debugging", 5)) == "high"
    assert effort_for_task(T("simple_query", 5)) == "low"
    assert effort_for_task(T("execution", 2)) == "low"
    assert effort_for_task(T("execution", 7)) == "high"
    assert effort_for_task(T("execution", 5)) == "medium"
    assert effort_for_task(T("execution", None)) == "medium"
```

- [ ] **Step 2: Run tests to confirm they fail**

Run: `pytest tests/unit/test_reasoning_policy.py -q` from `backend/`.
Expected: `ModuleNotFoundError: No module named 'backend.services.reasoning_policy'`.

- [ ] **Step 3: Implement `backend/services/reasoning_policy.py`**

Implement:
- `EFFORT_ORDER = ("none", "minimal", "low", "medium", "high", "xhigh", "max")`, `VALID_EFFORTS = frozenset(EFFORT_ORDER)`.
- `TASK_EFFORT`: `routing/summarization/extraction/reincarnation_summary/ethos_compression = "none"`, `chat_stream/skill_rag/ab_test/task_simple = "low"`, `chat_tools/skill_creation/auto_delegation/workflow_planning/codegen/prompt_generation/task_standard = "medium"`, `critic/deep_think/task_hard = "high"`.
- `ThinkingCapability(family: str, supported: tuple[str, ...], can_disable: bool, sampling: str)`.
- `ThinkingPlan(family: str, effort: str, active: bool, kwargs: dict, sampling: str, min_output_tokens: int, mode: str)`.
- `_clamp_level(requested, supported)`: choose the highest supported level whose rank <= requested; if none, choose `supported[0]`.
- Provider detection:
  - Provider normalization handles enum/string (`ProviderType.ANTHROPIC` / `"ANTHROPIC"` / `"anthropic"`).
  - Anthropic adaptive regex: `claude-(fable|mythos|opus-(?:4[-.](?:6|7|8)|5)|sonnet-(?:4[-.]?6|5)|haiku-5)` (also tolerate `claude-opus-5-6`, `claude-sonnet-5-6`, spaces instead of hyphens). Adaptive 4.6 supports `("low","medium","high","max")` (no `xhigh`); all other adaptive supports `("low","medium","high","xhigh","max")`. `sampling="temperature_one"`. Disable payload `{"extra_body": {"thinking": {"type": "disabled"}}}`. Active payload `{"extra_body": {"thinking": {"type": "adaptive"}, "output_config": {"effort": level}}}`.
  - Anthropic legacy (`claude-opus-4-5`, `claude-haiku-4-5`, `claude-3-7-sonnet`, etc. matched by legacy hint `claude-(fable|mythos|opus|sonnet|haiku)-?(3[-.]?7|4|5)`): supported `("low","medium","high","xhigh","max")`, `can_disable=True`, `sampling="temperature_one"`, disable `{}` (omit), active `{"thinking":{"type":"enabled","budget_tokens": budget}, "temperature": 1}` with budgets low=2000, minimal=1024, medium=8000, high=16000, xhigh/max=32000.
  - OpenAI/Azure: reasoning pattern `(^|[-/])(o1|o3|o4|gpt-5|gpt-6)` plus `codex`. `o1/o3/o4`: supported `("low","medium","high")`, cannot disable, sampling strip. `gpt-5*`: supported `("minimal","low","medium","high")`, cannot disable, sampling strip. `gpt-6*`: supported `("low","medium","high","xhigh")`, cannot disable, sampling strip. Payload `{"extra_body":{"reasoning_effort": level}}`.
  - Groq/Mistral/Together/Local/Custom/generic `openai` pattern (`gpt-oss|qwen|r1|qwq|reason|thinking|z1|magistral|deepseek`): supported `("minimal","low","medium","high","xhigh","max")`, `can_disable=True` (payload `{"extra_body":{"reasoning_effort":"none"}}` when disabled), sampling strip. No capability for `gpt-4o` and unknown non-matching models.
  - Gemini: patterns `gemini-2.5` (supported `("minimal","low","medium","high")`, can_disable=True), `gemini-helium` (supported `("minimal","low","medium","high","xhigh")`, cannot disable), `gemini-3`/`gemini-3.1-flash-lite`/`gemini-3-flash` (supported `("minimal","low","medium","high")`, cannot disable), `gemini-4` (supported `("low","medium","high","xhigh")`; neon/helium/hydrogen may include xhigh; cannot disable). Payload always `{"extra_body":{"reasoning_effort": level}}`; disabled payload `{"extra_body":{"reasoning_effort":"none"}}` only when `can_disable`; otherwise active at clamped minimum. Sampling `keep`.
  - DeepSeek: provider DEEPSEEK (all models) or model matching `deepseek|reasoner` under compatible providers. Supported `("minimal","low","medium","high","xhigh","max")`; can_disable=True; sampling strip. Payload mapping: minimal/low -> `low`, medium/high/xhigh -> `high`, max -> `max`; active `{"extra_body":{"thinking":{"type":"enabled"},"reasoning_effort": mapped}}`; disabled `{"extra_body":{"thinking":{"type":"disabled"}}}`.
  - Moonshot K3 (`kimi-k3*` or `k3*`): `k3.2` supported `("low","medium","high","xhigh","max")`; other K3 supported `("low","high","max")`; cannot disable; sampling `temperature_one`; payload always `{"extra_body":{"reasoning_effort": level}}` and **no** `thinking` field. Moonshot legacy K2/Kimi (matched `k2|kimi` when not K3) uses DeepSeek-style payload with supported `("low","medium","high","xhigh","max")`, can_disable=True, sampling strip.
- `min_output_tokens`: active plans use low/minimal=1024, medium=2048, high=4096, xhigh/max=8192; disabled/empty=0.
- `build_thinking_plan` computes effective `cap_effort(config_effort, requested_effort)`. If no capability: `ThinkingPlan(family="none", effort="none", active=False, kwargs={}, sampling="keep", min_output_tokens=0, mode="none")`. If effective == "none" and cannot disable: clamp to minimum supported and mark active (mode per family). If effective == "none" and can disable: `active=False`, return disable payload and sampling keep. Otherwise clamp effective to supported and build payload.
- `effort_for_task(task)`:
  - normalize task type (`value` if enum).
  - hard types: `debugging`, `code_review`, `planning`, `system_analysis`, `decision`, `analysis`, `research` -> `"high"`.
  - simple types: `simple_query`, `confirmation` -> `"low"`.
  - `complexity_score`: int >= 7 -> `"high"`, <= 3 -> `"low"`; else `"medium"`.
- Keep `TASK_EFFORT` keys stable so later tasks can reference them.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_reasoning_policy.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add backend/services/reasoning_policy.py backend/tests/unit/test_reasoning_policy.py
git commit -m "feat(reasoning): add provider capability registry and task effort policy"
```

---

### Task 2: Provider thinking plan integration (OpenAI-compatible + Gemini)

**Files:**
- Modify: `backend/services/model_provider.py` (`PROVIDER_THINKING` region around lines 755–881, `OpenAICompatibleProvider` lines 883–1458)
- Test: `backend/tests/unit/test_model_provider_thinking.py` (extend/rewrite stale expectations)
- Test: `backend/tests/unit/test_agent_loop_thinking.py` (extend forwarding assertions)

**Interfaces:**
- Consumes: `build_thinking_plan`, `ThinkingPlan` from Task 1.
- Produces:
  - `BaseModelProvider._thinking_plan(kwargs) -> ThinkingPlan`
  - `BaseModelProvider._apply_thinking_plan(create_kwargs, plan) -> None`
  - `BaseModelProvider._resolve_thinking_plan(effort=None) -> ThinkingPlan`
  - `_resolve_thinking_kwargs(config, effort=None) -> dict` (kept for existing tests/callers; wraps `plan.kwargs`)
  - `is_thinking_config(config) -> bool` (True when the config's effective default plan has non-empty payload or is active always-on)
  - `OpenAICompatibleProvider.generate/stream_generate/generate_with_tools` honor `thinking_effort` kwarg.

- [ ] **Step 1: Update tests to the new payload contract**

Replace stale expectations in `test_model_provider_thinking.py`:
- `OpenAI gpt-6.3-astra high -> extra_body.reasoning_effort low?` No: high -> `high`; xhigh -> `xhigh`; max -> `xhigh`. Use `gpt-5.6` xhigh -> `xhigh` (still supported by gpt-5.6? gpt-5 family caps at high in policy, so use a generic provider or gpt-6 for xhigh test). Keep separate tests:
  - gpt-4o noop.
  - `gpt-6.3-astra` high -> `high`; max -> `xhigh`.
  - `o4-mini` xhigh -> `high`.
  - `DEEPSEEK` medium -> `{"thinking":{"type":"enabled"},"reasoning_effort":"high"}`; none -> `{"thinking":{"type":"disabled"}}`; xhigh -> high; max -> max.
  - `GEMINI` 2.5 low -> `{"reasoning_effort":"low"}`; 2.5 none -> none; 3.5 (map to `gemini-3.5-pro` if policy treats 3.x) high; 4-carbon none -> low; xhigh on 3 -> high.
  - `MOONSHOT` kimi-k3.2-flash high -> only `reasoning_effort`; no thinking key; none -> low.
  - Anthropic tests updated: opus-4-8 none -> disabled payload (not `{}`); opus-5-6 adaptive; opus-4-6 xhigh -> high; legacy opus-4-5 budget; haiku-5-5 adaptive.
  - Add `test_config_effort_caps_per_call_override` using `_resolve_thinking_kwargs(cfg, "xhigh")` on a config with `effort="medium"` -> medium.
- In `test_agent_loop_thinking.py`:
  - Anthropic adaptive forwarded; legacy budget forwarded; none forwards `extra_body.thinking = {"type":"disabled"}` for adaptive (for legacy none no thinking keys); OpenAI gpt-6 xhigh forwarded.
  - Add `thinking_effort` override test: config effort high, call `thinking_effort="low"` -> low payload; config effort low, call `thinking_effort="high"` -> low.
  - Add sampling params test: OpenAI reasoning active `create_kwargs` has no `temperature`/`top_p`; DeepSeek active no temperature/top_p; Anthropic active temperature == 1; Moonshot K3 active temperature == 1.
  - Add max_tokens floor test: call with `max_tokens=600`, config high -> create_kwargs max_tokens >= 4096 (high plan floor) for OpenAI-compatible.

- [ ] **Step 2: Run tests to confirm failures**

Run: `pytest tests/unit/test_model_provider_thinking.py tests/unit/test_agent_loop_thinking.py -q` from `backend/`.
Expected: failures on new payload shapes and missing `thinking_effort` override.

- [ ] **Step 3: Implement policy integration in `model_provider.py`**

- Import `build_thinking_plan`, `ThinkingPlan` from `backend.services.reasoning_policy`.
- Keep `PROVIDER_THINKING` / `_ANTHROPIC_ADAPTIVE` exported names if other modules import them (search first). Simplify `_resolve_thinking_kwargs(config, effort=None)` to:
  ```python
  plan = build_thinking_plan(
      getattr(config, "provider", ""),
      getattr(config, "default_model", ""),
      getattr(config, "effort", "none"),
      effort,
  )
  return plan.kwargs
  ```
  (`is_thinking_config` can remain `_resolve_thinking_kwargs(config) != {}`; update `_thinking_mode_from_kwargs` to classify the new shapes, including `reasoning_effort` only and disabled thinking; or prefer plan mode where available.)
- On `BaseModelProvider`:
  ```python
  def _thinking_plan(self, kwargs: Dict[str, Any]) -> ThinkingPlan:
      requested = kwargs.pop("thinking_effort", None)
      return build_thinking_plan(
          getattr(self.config, "provider", ""),
          getattr(self.config, "default_model", ""),
          getattr(self.config, "effort", "none"),
          requested,
      )

  def _resolve_thinking_plan(self, effort: Optional[str] = None) -> ThinkingPlan:
      return build_thinking_plan(
          getattr(self.config, "provider", ""),
          getattr(self.config, "default_model", ""),
          getattr(self.config, "effort", "none"),
          effort,
      )

  def _apply_thinking_plan(self, create_kwargs: Dict[str, Any], plan: ThinkingPlan) -> None:
      if plan.kwargs:
          create_kwargs.update(plan.kwargs)
      if plan.sampling == "strip":
          create_kwargs.pop("temperature", None)
          create_kwargs.pop("top_p", None)
      elif plan.sampling == "temperature_one":
          create_kwargs["temperature"] = 1
      if plan.min_output_tokens:
          current = create_kwargs.get("max_tokens") or 0
          if current < plan.min_output_tokens:
              create_kwargs["max_tokens"] = plan.min_output_tokens
  ```
  Note: `kwargs.pop` is safe because `**kwargs` is a local dict in each method. In `generate_with_tools`, call `plan = self._thinking_plan(kwargs)` once before the loop and apply inside the loop.
- `OpenAICompatibleProvider.generate`: remove `**self._thinking_kwargs()` from dict literal and instead build dict, then `self._apply_thinking_plan(create_kwargs, plan)` before `client.chat.completions.create`. Same for `stream_generate`. Same for each loop iteration in `generate_with_tools`.
- `OpenAICompatibleProvider.generate_with_tools` final streaming call copies `create_kwargs` (already includes plan); keep.
- `_log_usage`: accept optional `thinking_plan: Optional[ThinkingPlan] = None`; use `plan` for metadata (`thinking_mode=plan.mode`, `effort=plan.effort`, budget from plan kwargs) and fall back to existing config resolution when None. Pass `thinking_plan=plan` from provider methods when available (include error-path logging too).
- `_thinking_mode_from_kwargs` remains used by existing tests; make it recognize:
  - adaptive: `extra_body.output_config` or `extra_body.thinking.type == adaptive`
  - disabled: `extra_body.thinking.type == disabled` or `extra_body.reasoning_effort == none`
  - deepseek: `extra_body.thinking` + reasoning_effort
  - openai: `extra_body.reasoning_effort` (generic; gemini shares this shape, `_log_usage` uses plan.mode instead)
  - budget: top-level thinking.
- Keep `_enforce_anthropic_budget_max_tokens` unchanged.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_reasoning_policy.py tests/unit/test_model_provider_thinking.py tests/unit/test_agent_loop_thinking.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/services/model_provider.py backend/tests/unit/test_model_provider_thinking.py backend/tests/unit/test_agent_loop_thinking.py
git commit -m "fix(reasoning): emit provider-correct thinking payloads with per-call effort override"
```

---

### Task 3: Anthropic text extraction, reasoning output, and Local fallback

**Files:**
- Modify: `backend/services/model_provider.py` (`AnthropicProvider` lines 1459–1900, `LocalProvider` lines 1905–1990)
- Test: `backend/tests/unit/test_agent_loop_thinking.py`
- Test: `backend/tests/unit/test_model_provider_thinking.py`

**Interfaces:**
- Produces helper `_anthropic_text_blocks(content) -> str` and `_anthropic_thinking_blocks(content) -> str`.
- `AnthropicProvider.generate` returns `"thinking_text"` when thinking blocks are present and extracts text from text blocks, not index 0.
- `OpenAICompatibleProvider.generate` returns `"thinking_text"` from `reasoning_content` when present.
- `LocalProvider.generate` and `_fallback_local_generate` forward active thinking (Ollama `"think": True` in raw fallback).

- [ ] **Step 1: Add failing tests**

In `test_agent_loop_thinking.py`:
- `test_anthropic_generate_skips_thinking_block_for_content`: mock `client.messages.create` returning content `[SimpleNamespace(type="thinking", thinking="secret"), SimpleNamespace(type="text", text="answer")]`; call `AnthropicProvider(config).generate(...)`; assert result `content == "answer"` and `thinking_text == "secret"`.
- `test_anthropic_generate_with_tools_preserves_thinking_blocks_in_history`: fake loop first response `stop_reason="tool_use"` with content `[thinking block, tool_use block]`; second `end_turn` with text; assert the second `messages.create` call's conversation includes the first response's thinking block object (or type thinking) alongside tool_use.
- `test_local_fallback_receives_thinking` (monkeypatch `_get_cached_sdk_client` to raise then monkeypatch `aiohttp.ClientSession` or easier monkeypatch `_fallback_local_generate` and assert called with active plan/kwargs; choose one). Minimum: assert `_fallback_local_generate` receives kwargs with `thinking_effort` and includes `"think": True` for active capability.
- In `test_model_provider_thinking.py`: `test_openai_generate_returns_reasoning_content`: mock message with `content="answer"` and `reasoning_content="because"`; assert returned `thinking_text == "because"`.

- [ ] **Step 2: Run tests; expect failures**

Run: `pytest tests/unit/test_agent_loop_thinking.py tests/unit/test_model_provider_thinking.py -q`

- [ ] **Step 3: Implement**

- In `AnthropicProvider.generate`:
  - Replace `content = response.content[0].text if response.content else ""` with:
    ```python
    text_parts = [
        getattr(b, "text", "") for b in (response.content or [])
        if getattr(b, "type", None) == "text" or hasattr(b, "text")
    ]
    content = "".join(p for p in text_parts if p)
    thinking_parts = [
        getattr(b, "thinking", "") for b in (response.content or [])
        if getattr(b, "type", None) == "thinking"
    ]
    thinking_text = "".join(p for p in thinking_parts if p)
    ```
  - Return `"thinking_text": thinking_text`.
  - Use `self._thinking_plan(kwargs)` + `_apply_thinking_plan` (Task 2's helper) in `generate`, `stream_generate`, `generate_with_tools`; ensure `_enforce_anthropic_budget_max_tokens` still runs and temperature fallback only when `"temperature"` not in create_kwargs. For adaptive active plan, `_apply_thinking_plan` sets temperature=1. For disabled adaptive, temperature falls back to configured.
  - `generate_with_tools` final text extraction uses same helper; also return last `thinking_text` in result when available (not required for tool loop but useful for deep_think if switched later).
- In `OpenAICompatibleProvider.generate`: capture `msg = response.choices[0].message`, `content = msg.content`, `thinking_text` via helper:
  ```python
  def _reasoning_content_from_message(msg) -> str:
      value = getattr(msg, "reasoning_content", None)
      if value is None:
          extra = getattr(msg, "model_extra", None)
          if isinstance(extra, dict):
              value = extra.get("reasoning_content")
      return value if isinstance(value, str) else ""
  ```
  Return `"thinking_text": thinking_text`.
- In `LocalProvider.generate`: plan = `self._thinking_plan(kwargs)`; include plan kwargs via `_apply_thinking_plan` (build create kwargs); return `thinking_text`; on exception call `_fallback_local_generate(system_prompt, user_message, kwargs, plan)`.
  In fallback raw body add `"think": True` when `plan.active` (Ollama thinking toggle). Include max_tokens from applied plan? Simpler pass `max_tokens` already from kwargs; keep options; if plan.active set `"think": True`.
- Do not forward reasoning deltas to user in `stream_generate`; only text content yields.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_agent_loop_thinking.py tests/unit/test_model_provider_thinking.py tests/unit/test_reasoning_policy.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/services/model_provider.py backend/tests/unit/test_agent_loop_thinking.py backend/tests/unit/test_model_provider_thinking.py
git commit -m "fix(reasoning): extract text blocks safely and surface provider thinking"
```

---

### Task 4: Tool-loop reasoning round-trip (DeepSeek / Moonshot / OpenAI-compatible)

**Files:**
- Modify: `backend/services/model_provider.py` (`_assemble_stream_turn`, `OpenAICompatibleProvider.generate_with_tools`)
- Test: `backend/tests/unit/test_agent_loop_thinking.py`

**Interfaces:**
- Consumes: `_reasoning_content_from_message`.
- Produces: assistant turns in `result["messages"]` include `"reasoning_content"` whenever the API returned it, and append it to the next request.

- [ ] **Step 1: Add failing tests**

In `test_agent_loop_thinking.py`:
- `test_openai_tool_loop_roundtrips_reasoning_content`:
  - Mock `client.chat.completions.create` with an async side-effect sequence: first response finish_reason `"tool_calls"` with `message.content=None`, `message.tool_calls=[tool call]`, `message.reasoning_content="step 1 plan"`; second response finish_reason `"stop"` with content `"done"`, reasoning_content `"step 2"`.
  - Call `OpenAICompatibleProvider(_ThinkConfig("DEEPSEEK", "deepseek-v4-pro", "high")).generate_with_tools(...)` with a dummy tool executor.
  - Assert second call kwargs `messages` contains an assistant message with `"reasoning_content": "step 1 plan"` and the tool result message.
  - Assert result `messages` includes reasoning_content on assistant turns.
- `test_stream_assembly_collects_reasoning_content`: call `_assemble_stream_turn` with a fake stream whose deltas have `reasoning_content` then `content`; assert returned msg has both.

- [ ] **Step 2: Run tests; expect failure**

Run: `pytest tests/unit/test_agent_loop_thinking.py::test_openai_tool_loop_roundtrips_reasoning_content -q`

- [ ] **Step 3: Implement**

- `_assemble_stream_turn`: maintain `acc_reasoning: List[str]`; in delta loop read `getattr(delta, "reasoning_content", None)` and append; include `msg["reasoning_content"] = "".join(acc_reasoning)` when non-empty.
- In `generate_with_tools` blocking branch:
  - Extract `reasoning_text = _reasoning_content_from_message(msg)` before appending.
  - Build assistant turn dict with content and tool_calls as today; if `reasoning_text`, include `"reasoning_content": reasoning_text`.
  - Use a helper to avoid duplicate try/except construction, e.g. `_assistant_message_dict(content, tool_calls, reasoning_text)`.
- `_assemble_stream_turn` branch: `msg` already contains reasoning_content; ensure conversation append doesn't strip it.
- Do not include `reasoning_content` when empty/None (some upstreams reject unknown null fields).
- DeepSeek note: this satisfies docs requirement to pass back `reasoning_content` of all previous turns whenever `tools` is sent. Moonshot K3 docs also require reasoning_content retention in tool loops.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_agent_loop_thinking.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/services/model_provider.py backend/tests/unit/test_agent_loop_thinking.py
git commit -m "fix(reasoning): round-trip reasoning_content across tool turns"
```

---

### Task 5: Thread per-call `thinking_effort` through LLMClient and ModelService

**Files:**
- Modify: `backend/core/llm_client.py` (`generate` line ~282, `generate_with_tools` line ~441, `decide` line ~662)
- Modify: `backend/services/model_provider.py` (`ModelService.generate_with_agent` line ~2311, `generate_with_agent_tools` line ~2374)
- Test: `backend/tests/unit/test_reasoning_service_threading.py` (new)

**Interfaces:**
- Produces: optional `thinking_effort` parameter on:
  - `LLMClient.generate(..., thinking_effort: Optional[str] = None)`
  - `LLMClient.generate_with_tools(..., thinking_effort: Optional[str] = None)`
  - `LLMClient.decide(..., thinking_effort: Optional[str] = None)` where default is `TASK_EFFORT["routing"]` (`"none"`).
  - Provider calls receive `thinking_effort` kwarg; config remains ceiling.
- Also `ModelService.generate_with_agent` supports `agent=None` when `system_prompt_override` is provided (needed by workflow planner and other system calls).

- [ ] **Step 1: Write failing tests** `backend/tests/unit/test_reasoning_service_threading.py`:

```python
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
    # call LLMClient.generate with agent=None and explicit config_id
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
    provider = SimpleNamespace(generate=AsyncMock(return_value={"content": "ok"}))
    async def fake_get_provider(user_id, config_id):
        return provider
    monkeypatch.setattr(mp.ModelService, "get_provider", fake_get_provider)
    result = await mp.ModelService.generate_with_agent(
        None, "hello", system_prompt_override="sys", thinking_effort="low",
    )
    assert result["content"] == "ok"
    assert provider.generate.call_args.kwargs["thinking_effort"] == "low"
```

Note: adapt the tests to avoid real API key manager side effects by monkeypatching `api_key_manager.mark_key_success`, `record_spend`, `mark_key_failed`, and `guard_model_response` if needed (they are no-ops in unit env, but keep isolation). `SimpleNamespace` agent lacks `ethos`; this also proves `agent=None` / minimal object handling.

- [ ] **Step 2: Run tests; expect failures**

Run: `pytest tests/unit/test_reasoning_service_threading.py -q`

- [ ] **Step 3: Implement**

- `LLMClient.generate`: add `thinking_effort: Optional[str] = None` before `**kwargs`; pass `thinking_effort=thinking_effort` to `ModelService.generate_with_agent`. If None, still safe to pass None (provider treats None as "use config ceiling").
- `LLMClient.generate_with_tools`: add `thinking_effort: Optional[str] = None`; pass to `ModelService.generate_with_agent_tools`.
- `LLMClient.decide`: add `thinking_effort: Optional[str] = None`; set `effort = thinking_effort if thinking_effort is not None else TASK_EFFORT["routing"]`; pass `thinking_effort=effort` to `generate_with_tools`.
- `ModelService.generate_with_agent`: guard all `agent.*` access:
  ```python
  if system_prompt_override:
      system_prompt = system_prompt_override
  elif agent is not None and getattr(agent, "ethos", None):
      system_prompt = agent.ethos.mission_statement
  else:
      system_prompt = "You are an AI assistant."
  if agent is not None and getattr(agent, "ethos", None):
      ... existing behavioral rules ...
  ```
  Keep boundary string/guard behavior identical.
- `ModelService.generate_with_agent_tools` already forwards `**kwargs` to provider, so `thinking_effort` flows; ensure `caller_tools`/`caller_tool_choice` pops don't consume it.
- Add no changes to `ModelService.get_provider`.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_reasoning_service_threading.py tests/unit/test_agent_loop_thinking.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/core/llm_client.py backend/services/model_provider.py backend/tests/unit/test_reasoning_service_threading.py
git commit -m "feat(reasoning): thread per-call thinking effort through LLM client"
```

---

### Task 6: Wire task-aware profiles into every text call site

**Files:**
- Modify: `backend/services/agent_orchestrator.py` (execute_task loop ~280; tool codegen ~700)
- Modify: `backend/services/chat_service.py` (chat with tools ~488)
- Modify: `backend/api/routes/chat.py` (streaming chat ~726)
- Modify: `backend/services/decision_engine.py` (uses LLMClient.decide; no direct change if default routing none is enough, but add explicit `thinking_effort="none"` for clarity)
- Modify: `backend/services/auto_delegation_service.py` (~229)
- Modify: `backend/services/skill_rag.py` (~102, ~286)
- Modify: `backend/services/chat_context.py` (~280)
- Modify: `backend/services/ab_testing_service.py` (~265)
- Modify: `backend/services/reincarnation_service.py` (~1108)
- Modify: `backend/services/tool_code_generation.py` (~78)
- Modify: `backend/services/prompt_template_manager.py` (~681)
- Modify: `backend/models/entities/agents.py` (~770 compression)
- Modify: `backend/services/model_provider.py` (`ModelService.test_connection` ~2750)
- Test: `backend/tests/unit/test_reasoning_call_sites.py` (new; static/behavioural smoke for critical sites)

**Routing rule (implemented as constants/helpers):**
- `none`: routing/classification, chat-context summary, reincarnation summary, ethos compression, connection tests.
- `low`: skill-RAG answers, A/B runs, streaming simple chat.
- `medium`: task execution default/standard, chat with tools, auto-delegation/task decomposition, workflow planning, codegen (tool + orchestrator), prompt/skill generation.
- `high`: critic review, deep think, hard task execution (`effort_for_task` returns high for complex types / complexity >= 7).
- `xhigh`/`max`: never hardcoded at call sites; available only through config ceiling (user opts in).

- [ ] **Step 1: Add failing behaviour tests**

Create `backend/tests/unit/test_reasoning_call_sites.py` with:
- `test_execute_task_passes_profiled_effort` — monkeypatch `LLMClient.generate_with_tools` to capture kwargs, invoke `AgentOrchestrator._execute_task_inner` is heavy; instead test the helper directly and a lightweight source-free check via monkeypatching `effort_for_task`? Prefer unit-testing `effort_for_task` is already Task 1. Add test for `agent_orchestrator` by constructing orchestrator with minimal fake agent/task? Could be heavy. At minimum:
  - `test_streaming_chat_call_passes_low_effort` — difficult due SSE; could inspect `chat.py` via AST? Avoid fragile. Instead add a small pure helper `chat_profile_for(has_tools)`? Not needed.
  - Test critical changed call sites by mocking:
    - `tool_code_generation.ToolCodeGenerator.generate` with fake db/agent, monkeypatch `LLMClient.generate` to capture `thinking_effort == TASK_EFFORT["codegen"]`.
    - `chat_context` summary with fake provider monkeypatch `ModelService.get_provider` and assert `thinking_effort == "none"`.
    - `ab_testing` maybe heavy; skip if time.
  - Static test scanning source files for expected `thinking_effort=` tokens is acceptable as a cheap regression guard:
    ```python
    EXPECTED = {
      "backend/services/agent_orchestrator.py": ["thinking_effort=effort_for_task(task)", "thinking_effort=TASK_EFFORT[\"codegen\"]"],
      ...
    }
    ```
    Better to implement behaviour tests for key sites and rely on review for the rest. At minimum test `ToolCodeGenerator`, `chat_context`, and `LLMClient.decide` default.

- [ ] **Step 2: Run tests; expect failure**

Run: `pytest tests/unit/test_reasoning_call_sites.py -q`

- [ ] **Step 3: Implement wiring**

Use `from backend.services.reasoning_policy import TASK_EFFORT, effort_for_task` at each module (lazy import inside function where circular imports are a concern, e.g. orchestrator/tools).

- `agent_orchestrator._execute_task_inner`:
  - compute `thinking_effort = effort_for_task(task)` before `llm_client.generate_with_tools`; pass as kwarg.
  - tool-creation codegen (`llm_client.generate` around line 700): pass `thinking_effort=TASK_EFFORT["codegen"]`.
  - There may be other `llm_client.generate` call in orchestrator; grep and set appropriate profile (`"medium"` for codegen, `"low"` for simple).
- `chat_service.process_message` `llm_client.generate_with_tools`: pass `thinking_effort=TASK_EFFORT["chat_tools"]`.
- `api/routes/chat.py` `provider.stream_generate`: pass `thinking_effort=TASK_EFFORT["chat_stream"]`.
- `decision_engine.DecisionEngine.decide`: calls `llm.decide`; LLMClient default is routing none. To support injected `_llm` mocks without the new param, existing call remains valid; optionally pass only if signature accepts? Do not pass to injected fake; default inside LLMClient.decide is enough. Add comment.
- `auto_delegation_service`: `llm_client.generate(... thinking_effort=TASK_EFFORT["auto_delegation"])`.
- `skill_rag`:
  - execute: `llm.generate(... thinking_effort=TASK_EFFORT["skill_rag"])`.
  - `suggest_skill_creation`: `ModelService.generate_with_agent(... thinking_effort=TASK_EFFORT["skill_creation"])`.
- `chat_context`: `provider.generate(... thinking_effort=TASK_EFFORT["summarization"])` (none; current max_tokens=600 stays, no reasoning tokens consume it).
- `ab_testing_service`: `provider.generate(... thinking_effort=TASK_EFFORT["ab_test"])`.
- `reincarnation_service`: `llm_client.generate(... thinking_effort=TASK_EFFORT["reincarnation_summary"])`.
- `tool_code_generation`: `llm_client.generate(... thinking_effort=TASK_EFFORT["codegen"])`.
- `prompt_template_manager`: `ModelService.generate_with_agent(... thinking_effort=TASK_EFFORT["prompt_generation"])`.
- `agents.compress_ethos`: `ModelService.generate_with_agent(... thinking_effort=TASK_EFFORT["ethos_compression"])`.
- `model_provider.ModelService.test_connection`: `provider.generate(... max_tokens=20, thinking_effort="none")` so connection tests don't trigger expensive reasoning.
- Verify no text-model call site is missed:
  ```bash
  rg -n "\.generate\(|generate_with_tools\(|stream_generate\(|generate_with_agent\(" backend --glob "*.py" | rg -v "tests/|_fallback_local_generate|def generate|generate_with_tools\(self|stream_generate\(self"
  ```
  For each remaining LLM text call, either pass a profile or document why (e.g., media/non-text, already in list).
- Note: because config effort is a ceiling, call sites with `"none"` disable reasoning even when config is high; callers with `"high"` can still be capped by user config.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_reasoning_call_sites.py tests/unit/test_reasoning_policy.py tests/unit/test_reasoning_service_threading.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/services/agent_orchestrator.py backend/services/chat_service.py backend/api/routes/chat.py backend/services/decision_engine.py backend/services/auto_delegation_service.py backend/services/skill_rag.py backend/services/chat_context.py backend/services/ab_testing_service.py backend/services/reincarnation_service.py backend/services/tool_code_generation.py backend/services/prompt_template_manager.py backend/models/entities/agents.py backend/services/model_provider.py backend/tests/unit/test_reasoning_call_sites.py
git commit -m "feat(reasoning): route per-task reasoning effort across text call sites"
```

---

### Task 7: Repair critic and workflow planner LLM calls

**Files:**
- Modify: `backend/services/critic_agents.py` (`_execute_review` ~529, `_ai_review` ~543)
- Modify: `backend/services/workflow_planner.py` (`_llm_parse` ~105)
- Test: `backend/tests/unit/test_critic_ai_review.py` (new)
- Test: `backend/tests/unit/test_workflow_planner_llm.py` (new)

**Interfaces:**
- `CriticService._ai_review(db, critic, task, output_content, critic_type)` uses `LLMClient(db=db).generate(agent=critic, system_prompt_override=system_prompt, user_message=user_prompt, config_id=getattr(critic, "preferred_config_id", None), max_tokens=2048, thinking_effort=TASK_EFFORT["critic"])`.
- `WorkflowPlanner._llm_parse(message)` uses `LLMClient(db=None).generate(agent=None, user_message=message, config_id=self.model_config_id, system_prompt_override=_SYSTEM_PROMPT, max_tokens=1024, thinking_effort=TASK_EFFORT["workflow_planning"])` and reads `result["content"]`.

- [ ] **Step 1: Write failing tests**

`backend/tests/unit/test_critic_ai_review.py`:
```python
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
    critic = type("C", (), {"preferred_config_id": "cfg1", "preferred_review_model": "openai:gpt-4o-mini"})()
    task = type("T", (), {"description": "do it"})()
    verdict, reason, suggestions = await service._ai_review(None, critic, task, "output", CriticType.OUTPUT)
    assert verdict.value == "pass"
    assert captured["thinking_effort"] == "high"
    assert captured["config_id"] == "cfg1"
```
(`_ai_review` may return a tuple/verdict; adjust assertions to existing `_parse_ai_verdict` shape after reading it.)

`backend/tests/unit/test_workflow_planner_llm.py`:
```python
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
```
(Adjust `_parse_ai_verdict` return shape based on current code; it returns `(verdict, reason, suggestions)` likely.)

- [ ] **Step 2: Run tests; expect failures**

Run: `pytest tests/unit/test_critic_ai_review.py tests/unit/test_workflow_planner_llm.py -q`
Expected: failures showing `ModelService.generate` missing / attribute errors.

- [ ] **Step 3: Implement**

- Critic:
  - `_execute_review`: change call to `await self._ai_review(db, critic, task, output_content, critic_type)`.
  - `_ai_review(self, db, critic, task, output_content, critic_type)`: build prompts as today; call `LLMClient(db=db).generate(...)`; `raw_response = result.get("content", "") or ""`; return `self._parse_ai_verdict(raw_response)`.
  - Keep fallback exception handling in `_execute_review` unchanged.
  - `preferred_review_model` remains informational/metadata; no longer used as provider prefix. If `critic.preferred_config_id` is None, LLMClient falls back to default active config; acceptable.
- WorkflowPlanner:
  - In `_llm_parse`, replace `svc = ModelService(); await svc.generate(...)` with `llm = LLMClient(db=None); result = await llm.generate(agent=None, user_message=message, config_id=self.model_config_id, system_prompt_override=_SYSTEM_PROMPT, max_tokens=1024, thinking_effort=TASK_EFFORT["workflow_planning"]); raw = (result.get("content") or "").strip()`.
  - Keep parse/fallback logic unchanged.
- Ensure `LLMClient`/`ModelService` can handle `agent=None` (Task 5).

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_critic_ai_review.py tests/unit/test_workflow_planner_llm.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/services/critic_agents.py backend/services/workflow_planner.py backend/tests/unit/test_critic_ai_review.py backend/tests/unit/test_workflow_planner_llm.py
git commit -m "fix(critics,workflow): route AI review and planning through LLMClient"
```

---

### Task 8: Rewrite deep_think tool on the unified provider path

**Files:**
- Modify: `backend/tools/deep_think_tool.py`
- Modify: `backend/tests/unit/test_deep_think_tool.py`

**Interfaces:**
- `DeepThinkTool.execute(problem, context=None, budget_tokens=8000, agent_id=None, db=None, **_kwargs)` returns same dict keys:
  `thinking_text`, `conclusion`, `confidence`, `provider_path`, `model_used`, `tokens_used`, `latency_ms`, `status`, `error`.
- `_pick_configs(db) -> list[UserModelConfig]` queries only existing fields:
  `UserModelConfig.status == ConnectionStatus.ACTIVE`, ordered by priority then default.
- Uses `PROVIDERS[config.provider]` and `provider.generate(...)`; no direct Anthropic SDK client, no `NATIVE_THINKING_MODELS`, no `ModelService._get_provider_class`.

- [ ] **Step 1: Rewrite tests** to run without patching a missing method:
  - Keep `test_deep_think_no_config` (db=None) and `test_deep_think_no_action` (db=None): no config -> `no_config`.
  - Add `test_pick_configs_uses_real_columns`: use a SQLite in-memory session with `UserModelConfig` table (only that table) and insert one active config + one inactive config; call `deep_think_tool._pick_configs(db)`; assert only active returned and no `AttributeError`/`OperationalError`. Use `Base.metadata.create_all(tables=[UserModelConfig.__table__])`; note `UserModelConfig` default values may need all non-null fields; use real constructor with provider enum, config_name, default_model, effort, status, api_key_encrypted maybe.
  - Or simpler MagicMock DB asserting `filter` called and `filter_by` not called:
    ```python
    db = MagicMock()
    q = db.query.return_value
    q.filter.return_value = q
    q.order_by.return_value = q
    q.all.return_value = [cfg]
    assert deep_think_tool._pick_configs(db) == [cfg]
    q.filter_by.assert_not_called()
    ```
  - `test_deep_think_native_path_uses_provider`: config with provider `ProviderType.ANTHROPIC`, model `claude-opus-5-6`, effort `high`; monkeypatch `backend.services.model_provider.PROVIDERS[ProviderType.ANTHROPIC]` to a FakeProvider returning `{"content": "answer", "thinking_text": "reasoning", "model": "claude-opus-5-6", "tokens_used": 42}` and recording kwargs. Mock db query chain. Call execute; assert `provider_path == "anthropic_native"`, conclusion "answer", thinking "reasoning", recorded `thinking_effort == "high"`.
  - `test_deep_think_cot_fallback_uses_provider`: config with provider `ProviderType.OPENAI`, model `gpt-4o`, effort `none`; FakeProvider returns XML in `content` and records kwargs; assert `provider_path == "cot_prompt"`, `thinking_effort == "none"` (or None) and conclusion stripped.
  - `test_deep_think_db_error_falls_back_no_config`: db.query raises; execute still returns `provider_path == "no_config"`.
- Ensure tests clean up monkeypatched `PROVIDERS` via `monkeypatch.setitem`; no import of deleted `NATIVE_THINKING_MODELS`.

- [ ] **Step 2: Run tests; expect failures**

Run: `pytest tests/unit/test_deep_think_tool.py -q`
Expected: AttributeError/invalid filter errors on old code; new tests fail before implementation.

- [ ] **Step 3: Implement `deep_think_tool.py`**

- Remove `NATIVE_THINKING_MODELS` and `_run_native_thinking`; keep `COT_SYSTEM_ADDENDUM`, XML helpers, confidence helper, singleton.
- `_pick_configs(db)`:
  ```python
  from backend.models.entities.user_config import UserModelConfig, ConnectionStatus
  try:
      return (
          db.query(UserModelConfig)
          .filter(UserModelConfig.status == ConnectionStatus.ACTIVE)
          .order_by(UserModelConfig.priority.asc(), UserModelConfig.is_default.desc())
          .all()
      )
  except Exception as exc:
      logger.warning("[DeepThinkTool] DB config lookup failed: %s", exc)
      return []
  ```
  (No `is_active` / `connection_status` attributes.)
- Selection:
  ```python
  configs = self._pick_configs(db) if db is not None else []
  if not configs:
      result = self._run_cot_no_config(problem, context)
  else:
      active_native = null
      for cfg in configs:
          cap = get_thinking_capability(cfg.provider, cfg.default_model)
          if cap is not None and cap_effort(getattr(cfg, "effort", "none"), "high") != "none":
              active_native = cfg
              break
      chosen = active_native or configs[0]
      result = await self._run_provider(config=chosen, problem=problem, context=context, agent_id=agent_id, budget_tokens=budget_tokens, use_native=active_native is not None)
  ```
  Careful: if chosen config's capability exists but ceiling is `none`, `use_native=False` => COT path, so `none` config doesn't pay native reasoning tokens but still provides scaffold.
- `_run_provider(...)`:
  - `from backend.services.model_provider import PROVIDERS`; `provider_cls = PROVIDERS.get(config.provider)`; if None raise ValueError.
  - `provider = provider_cls(config)` (handles base URL/key/rate limiter/logging).
  - `max_tokens = max(4096, min(int(budget_tokens) + 2000, 32000))` (use budget_tokens only as output headroom hint; no thinking budget).
  - If `use_native`:
    - system = context or "You are a careful, thorough reasoning assistant."
    - `result = await provider.generate(system_prompt=system, user_message=problem, max_tokens=max_tokens, thinking_effort=TASK_EFFORT["deep_think"], agentium_id=agent_id or "system")`
    - `thinking_text = result.get("thinking_text") or ""`
    - `conclusion = result.get("content") or ""`
    - `provider_path = "anthropic_native" if isinstance(provider, AnthropicProvider) else "provider_reasoning"` (import AnthropicProvider at top or check class name; prefer `isinstance` inside function to avoid circular).
    - If `thinking_text` empty, still return conclusion; confidence heuristic handles empty.
  - Else COT:
    - system = (context or "You are a careful reasoning assistant.") + COT_SYSTEM_ADDENDUM
    - `result = await provider.generate(..., max_tokens=max_tokens, temperature=0.3, thinking_effort="none", agentium_id=...)`
    - parse XML; return provider_path `"cot_prompt"`, model_used result model, tokens.
- `_run_cot_no_config` unchanged.
- `execute` outer try/except unchanged; error returns status error.
- Update docstring to remove stale Anthropic model names and mention unified path.
- Effective config ceiling: if cfg effort none, native path disabled; COT prompt still available.

- [ ] **Step 4: Run tests**

Run: `pytest tests/unit/test_deep_think_tool.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add backend/tools/deep_think_tool.py backend/tests/unit/test_deep_think_tool.py
git commit -m "fix(deep-think): use unified provider path and valid config query"
```

---

### Task 9: API and UI effort levels / model patterns

**Files:**
- Modify: `backend/api/routes/models.py` (`_VALID_EFFORTS` line ~42, `_validate_effort`, docstrings/error message)
- Modify: `frontend/src/components/models/ModelConfigForm.tsx` (`type Effort`, `THINKING_PROVIDERS`, effort select options)
- Modify: `frontend/src/types/index.ts` (`ModelConfig.effort`, `settings.effort`)
- Test: `backend/tests/unit/test_models_schema_effort.py`

**Interfaces:**
- API accepts `effort` values: `none|minimal|low|medium|high|xhigh|max`.
- UI mirrors backend thinking model patterns:
  - OPENAI/AZURE: `/(^|[-/])(o1|o3|o4|gpt-5|gpt-6|codex)/i`
  - ANTHROPIC: `/claude-(3[-.]?(5|7)|fable|mythos|opus|sonnet|haiku)/i`
  - GEMINI: `/gemini-(2\.5|3|3\.5|4|helium)/i`
  - DEEPSEEK: `/deepseek|reasoner/i`
  - MOONSHOT: `/k2|k3|kimi/i`
  - GROQ/MISTRAL/TOGETHER/LOCAL/CUSTOM: keep existing hints, add `gpt-6` where applicable (CUSTOM).
- Effort select options: None, Minimal, Low, Medium, High, X-High, Max.

- [ ] **Step 1: Update backend schema tests**

In `test_models_schema_effort.py`:
```python
@pytest.mark.parametrize("effort", ["none", "minimal", "low", "medium", "high", "xhigh", "max"])
def test_all_supported_efforts_pass(effort):
    cfg = ModelConfigCreate(**_minimal_kwargs(effort=effort))
    assert cfg.effort == effort
```
Keep invalid banana test and default none test.

- [ ] **Step 2: Run test; expect failure for minimal/max**

Run: `pytest tests/unit/test_models_schema_effort.py -q`

- [ ] **Step 3: Implement**

- Backend `_VALID_EFFORTS = {"none","minimal","low","medium","high","xhigh","max"}`; error message lists them.
- Update any `UserModelConfig` effort comment optional (`none|minimal|low|medium|high|xhigh|max`), no migration.
- Frontend:
  - `ModelConfigForm.tsx`: `type Effort = 'none' | 'minimal' | 'low' | 'medium' | 'high' | 'xhigh' | 'max';`
  - Update `THINKING_PROVIDERS` regexes as above; keep `COHERE` omitted.
  - Add `<option value="minimal">Minimal</option>` and `<option value="max">Max</option>`.
  - `types/index.ts`: update both effort unions.
- Add no new API field; mirror comments remain.

- [ ] **Step 4: Run backend test and frontend typecheck**

Run: `pytest tests/unit/test_models_schema_effort.py -q` from `backend/`.
Run: `npm run type-check` (or `npx tsc --noEmit` if no script) from `frontend/`; inspect `frontend/package.json` first and use its configured script.
Expected: backend test pass; TypeScript no errors.

- [ ] **Step 5: Commit**

```bash
git add backend/api/routes/models.py backend/tests/unit/test_models_schema_effort.py frontend/src/components/models/ModelConfigForm.tsx frontend/src/types/index.ts
git commit -m "feat(reasoning): support minimal/max efforts and update model thinking hints"
```

---

### Task 10: Final verification and regression sweep

**Files:** none (verification only; fix issues in-place if found, committing with the relevant task files)

- [ ] **Step 1: Run all reasoning/provider unit tests**

From `backend/`:
```bash
pytest tests/unit/test_reasoning_policy.py tests/unit/test_model_provider_thinking.py tests/unit/test_agent_loop_thinking.py tests/unit/test_deep_think_tool.py tests/unit/test_models_schema_effort.py tests/unit/test_reasoning_service_threading.py tests/unit/test_reasoning_call_sites.py tests/unit/test_critic_ai_review.py tests/unit/test_workflow_planner_llm.py -q
```
Expected: all pass.

- [ ] **Step 2: Run broader affected unit tests**

From `backend/`:
```bash
pytest tests/unit/test_agent_loop_thinking.py tests/unit/test_models_schema_effort.py tests/unit/test_deep_think_tool.py -q
```
Also grep/verify every LLM call site now either passes a profile or documents why not:
```bash
rg -n "\.generate\(|generate_with_tools\(|stream_generate\(|generate_with_agent\(" backend --glob "*.py" | rg -v "tests/|_fallback_local_generate|def generate|generate_with_tools\(self|stream_generate\(self"
```
Expected: all text-model call sites from Task 6 show a profile or are routing through `LLMClient.decide` (default none) / provider classes.

- [ ] **Step 3: Verify no stale provider payload/docs mismatch remains**

Check `_resolve_thinking_kwargs` no longer references Anthropic legacy for adaptive 5.x/haiku; no `thinkingConfig` camelCase in Gemini payload; DeepSeek/Moonshot reasoning_content round-trip test passes; Local fallback receives `think`; `deep_think` no longer uses nonexistent `is_active`/`connection_status` or `_get_provider_class`.

- [ ] **Step 4: Check working tree scope**

```bash
git status --short
```
Expected: only new/modified files from this plan plus the pre-existing `docs/documents/TODO.md` and deleted old plan/spec files, which must remain untouched.

- [ ] **Step 5: Commit verification fixes if any**

If verification found issues, stage only affected files and commit with a clear message; otherwise no extra commit needed.

---

## Routing rule summary (for README / future devs)

- **`none` / off:** routing/classification, summaries, ethos compression, connection tests.
- **`low` / fast:** simple chat streaming, skill-RAG answers, A/B runs, simple tasks (`SIMPLE_QUERY`, `CONFIRMATION`, complexity <= 3).
- **`medium` / balanced:** task execution default, chat with tools, auto-delegation, workflow planning, codegen, prompt/skill generation.
- **`high` / deep:** critics, `deep_think`, hard task types (`DEBUGGING`, `CODE_REVIEW`, `PLANNING`, `SYSTEM_ANALYSIS`, `DECISION`, `ANALYSIS`, `RESEARCH`) or complexity >= 7.
- **`xhigh` / `max`:** opt-in via model config ceiling only; no call site hardcodes frontier levels except `max` via user config.
- Effective effort = `min(call-site profile, config.effort)` where `none` disables; providers that cannot disable clamp to their lowest supported level. Config effort = `none` means no native reasoning anywhere.
