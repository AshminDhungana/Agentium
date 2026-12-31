"""Provider capability and task-level reasoning effort routing.

This module is intentionally dependency-free: it only describes what each
provider/model can accept and how a requested effort maps onto it.  Provider
implementations consume the resulting ``ThinkingPlan`` and turn it into SDK
kwargs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


EFFORT_ORDER: Tuple[str, ...] = (
    "none",
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
)
VALID_EFFORTS = frozenset(EFFORT_ORDER)
_EFFORT_RANK = {level: idx for idx, level in enumerate(EFFORT_ORDER)}

# Stable task profile names.  Call sites reference these instead of hardcoding
# magic effort strings.
TASK_EFFORT = {
    # Off / no native reasoning: cheap deterministic work.
    "routing": "none",
    "summarization": "none",
    "extraction": "none",
    "reincarnation_summary": "none",
    "ethos_compression": "none",
    "connection_test": "none",
    # Fast reasoning for straightforward responses.
    "chat_stream": "low",
    "skill_rag": "low",
    "ab_test": "low",
    "task_simple": "low",
    # Balanced reasoning for normal execution and generation.
    "chat_tools": "medium",
    "skill_creation": "medium",
    "auto_delegation": "medium",
    "workflow_planning": "medium",
    "codegen": "medium",
    "prompt_generation": "medium",
    "task_standard": "medium",
    # Deep reasoning for difficult / high-stakes work.
    "critic": "high",
    "deep_think": "high",
    "task_hard": "high",
}

_HARD_TASK_TYPES = frozenset({
    "debugging",
    "code_review",
    "planning",
    "system_analysis",
    "decision",
    "analysis",
    "research",
})
_SIMPLE_TASK_TYPES = frozenset({
    "simple_query",
    "confirmation",
})

_MIN_OUTPUT_TOKENS = {
    "minimal": 1024,
    "low": 1024,
    "medium": 2048,
    "high": 4096,
    "xhigh": 8192,
    "max": 8192,
}


@dataclass(frozen=True)
class ThinkingCapability:
    family: str
    supported: Tuple[str, ...]
    can_disable: bool
    sampling: str
    mode: str


@dataclass(frozen=True)
class ThinkingPlan:
    family: str
    effort: str
    active: bool
    kwargs: Dict[str, Any]
    sampling: str
    min_output_tokens: int
    mode: str


def normalize_effort(value: Any) -> str:
    """Normalize an effort value; unknown/blank values mean ``none``."""
    if value is None:
        return "none"
    raw = getattr(value, "value", value)
    if not isinstance(raw, str):
        return "none"
    level = raw.strip().lower()
    if level == "off":
        level = "none"
    return level if level in VALID_EFFORTS else "none"


def _is_valid_effort(value: Any) -> bool:
    if value is None:
        return False
    raw = getattr(value, "value", value)
    return isinstance(raw, str) and raw.strip().lower() in VALID_EFFORTS


def cap_effort(config_effort: Any, requested_effort: Any = None) -> str:
    """Apply the configured effort as a ceiling over a requested effort.

    ``requested_effort=None`` means use the configured effort.  An invalid
    request is ignored rather than silently lowering the ceiling to ``none``.
    """
    ceiling = normalize_effort(config_effort)
    if requested_effort is None:
        return ceiling
    if not _is_valid_effort(requested_effort):
        return ceiling
    requested = normalize_effort(requested_effort)
    if ceiling == "none":
        return "none"
    return requested if _EFFORT_RANK[requested] < _EFFORT_RANK[ceiling] else ceiling


def _clamp_level(requested: str, supported: Tuple[str, ...]) -> str:
    """Return the highest supported level <= requested, else the minimum."""
    req_rank = _EFFORT_RANK[requested]
    candidates = [s for s in supported if _EFFORT_RANK[s] <= req_rank]
    if candidates:
        return max(candidates, key=lambda s: _EFFORT_RANK[s])
    return min(supported, key=lambda s: _EFFORT_RANK[s])


def _provider_name(provider: Any) -> str:
    if provider is None:
        return ""
    value = getattr(provider, "value", provider)
    return str(value).strip().upper()


def _model_name(model: Any) -> str:
    if model is None:
        return ""
    raw = getattr(model, "value", model)
    return re.sub(r"[\s_]+", "-", str(raw).strip().lower())


_ANTHROPIC_ADAPTIVE_RE = re.compile(
    r"claude-(?:"
    r"(?:fable|mythos)-5(?:[-.]\d+)?"
    r"|opus-(?:4[-.](?:6|7|8)|5(?:[-.]\d+)?)"
    r"|sonnet-(?:4[-.]6|5(?:[-.]\d+)?)"
    r"|haiku-5(?:[-.]\d+)?"
    r")"
)
_ANTHROPIC_46_RE = re.compile(r"claude-(?:opus|sonnet)-4[-.]6")
_ANTHROPIC_LEGACY_RE = re.compile(
    r"claude-(?:3[-.]?7-sonnet|(?:opus|sonnet|haiku)-(?:3[-.]?7|4(?:[-.](?:0|1|5))?))"
)
_OPENAI_O_RE = re.compile(r"(^|[-/])(o1|o3|o4)(?:$|[-.])")
_OPENAI_GPT6_RE = re.compile(r"(^|[-/])gpt-6(?:$|[-.])")
_OPENAI_GPT5_RE = re.compile(r"(^|[-/])gpt-5(?:$|[-.])")
_OPENAI_GENERIC_RE = re.compile(
    r"(^|[-/])(gpt-oss|qwen|r1|qwq|reason|thinking|z1|magistral)"
)
_KIMI_K3_RE = re.compile(r"(kimi-k3|(^|[-/])k3(?:$|[-.]))")
_KIMI_K3_2_RE = re.compile(r"k3[-.]?2")


def _anthropic_capability(model: str) -> Optional[ThinkingCapability]:
    if _ANTHROPIC_ADAPTIVE_RE.search(model):
        supported = ("low", "medium", "high", "max") if _ANTHROPIC_46_RE.search(model) else (
            "low", "medium", "high", "xhigh", "max"
        )
        return ThinkingCapability(
            family="anthropic_adaptive",
            supported=supported,
            can_disable=True,
            sampling="temperature_one",
            mode="adaptive",
        )
    if _ANTHROPIC_LEGACY_RE.search(model):
        return ThinkingCapability(
            family="anthropic_legacy",
            supported=("low", "medium", "high", "xhigh", "max"),
            can_disable=True,
            sampling="temperature_one",
            mode="budget",
        )
    return None


def _openai_capability(model: str) -> Optional[ThinkingCapability]:
    if _OPENAI_GPT6_RE.search(model):
        return ThinkingCapability(
            family="openai_reasoning",
            supported=("low", "medium", "high", "xhigh"),
            can_disable=False,
            sampling="strip",
            mode="openai",
        )
    if _OPENAI_GPT5_RE.search(model):
        return ThinkingCapability(
            family="openai_reasoning",
            supported=("minimal", "low", "medium", "high"),
            can_disable=False,
            sampling="strip",
            mode="openai",
        )
    if _OPENAI_O_RE.search(model):
        return ThinkingCapability(
            family="openai_reasoning",
            supported=("low", "medium", "high"),
            can_disable=False,
            sampling="strip",
            mode="openai",
        )
    if "codex" in model:
        return ThinkingCapability(
            family="openai_reasoning",
            supported=("minimal", "low", "medium", "high"),
            can_disable=False,
            sampling="strip",
            mode="openai",
        )
    return None


def _gemini_capability(model: str) -> Optional[ThinkingCapability]:
    if "gemini-2.5" in model:
        return ThinkingCapability(
            family="gemini_25",
            supported=("minimal", "low", "medium", "high"),
            can_disable=True,
            sampling="keep",
            mode="gemini",
        )
    if "gemini-helium" in model:
        return ThinkingCapability(
            family="gemini_4_helium",
            supported=("minimal", "low", "medium", "high", "xhigh"),
            can_disable=False,
            sampling="keep",
            mode="gemini",
        )
    if "gemini-4" in model or any(x in model for x in ("gemini-neon", "gemini-hydrogen", "gemini-carbon")):
        if "carbon" in model:
            supported = ("low", "medium", "high")
        else:
            supported = ("low", "medium", "high", "xhigh")
        return ThinkingCapability(
            family="gemini_4",
            supported=supported,
            can_disable=False,
            sampling="keep",
            mode="gemini",
        )
    if "gemini-3" in model or "gemini-3.5" in model:
        return ThinkingCapability(
            family="gemini_3",
            supported=("minimal", "low", "medium", "high"),
            can_disable=False,
            sampling="keep",
            mode="gemini",
        )
    return None


_UNSUPPORTED_PROVIDERS = frozenset({"COHERE", "OPENROUTER", "XAI"})


def get_thinking_capability(provider: Any, model: Any) -> Optional[ThinkingCapability]:
    """Return the reasoning capability for a provider/model pair, or None."""
    prov = _provider_name(provider)
    m = _model_name(model)

    if prov in _UNSUPPORTED_PROVIDERS:
        return None
    if prov == "ANTHROPIC":
        return _anthropic_capability(m)
    if prov in {"OPENAI", "AZURE_OPENAI", "AZURE", "CUSTOM", "OPENAI_COMPATIBLE"}:
        cap = _openai_capability(m)
        if cap is not None:
            return cap
    if prov == "GEMINI" or m.startswith("gemini-"):
        cap = _gemini_capability(m)
        if cap is not None:
            return cap
    if prov == "DEEPSEEK" or "deepseek" in m or "reasoner" in m:
        return ThinkingCapability(
            family="deepseek",
            supported=("minimal", "low", "medium", "high", "xhigh", "max"),
            can_disable=True,
            sampling="strip",
            mode="deepseek",
        )
    if _KIMI_K3_RE.search(m):
        supported = (
            ("low", "medium", "high", "xhigh", "max")
            if _KIMI_K3_2_RE.search(m)
            else ("low", "high", "max")
        )
        return ThinkingCapability(
            family="moonshot_k3",
            supported=supported,
            can_disable=False,
            sampling="temperature_one",
            mode="moonshot",
        )
    if "k2" in m or "kimi" in m:
        return ThinkingCapability(
            family="moonshot_legacy",
            supported=("low", "medium", "high", "xhigh", "max"),
            can_disable=True,
            sampling="strip",
            mode="moonshot_legacy",
        )

    # NOTE: Non-reasoning Moonshot models (e.g. ``moonshot-v1-8k``) and
    # unsupported/aggregator providers (handled by _UNSUPPORTED_PROVIDERS above)
    # intentionally return None so no reasoning parameter is emitted.

    # Generic OpenAI-compatible reasoning models (Groq, Mistral, Together,
    # Local, etc.) only get reasoning params when the model is recognizable.
    if _OPENAI_GENERIC_RE.search(m):
        return ThinkingCapability(
            family="openai_generic",
            supported=("minimal", "low", "medium", "high", "xhigh", "max"),
            can_disable=True,
            sampling="strip",
            mode="openai",
        )
    return None


def is_thinking_supported(provider: Any, model: Any) -> bool:
    return get_thinking_capability(provider, model) is not None


_ANTHROPIC_BUDGET = {
    "minimal": 1024,
    "low": 2000,
    "medium": 8000,
    "high": 16000,
    "xhigh": 32000,
    "max": 32000,
}
_DEEPSEEK_EFFORT = {
    "minimal": "low",
    "low": "low",
    "medium": "high",
    "high": "high",
    "xhigh": "high",
    "max": "max",
}


def _disable_kwargs(cap: ThinkingCapability) -> Dict[str, Any]:
    if cap.family == "anthropic_adaptive":
        return {"extra_body": {"thinking": {"type": "disabled"}}}
    if cap.family in {"anthropic_legacy"}:
        return {}
    if cap.family in {"deepseek", "moonshot_legacy"}:
        return {"extra_body": {"thinking": {"type": "disabled"}}}
    if cap.family.startswith("gemini"):
        return {"extra_body": {"reasoning_effort": "none"}}
    if cap.family == "openai_generic":
        return {"extra_body": {"reasoning_effort": "none"}}
    return {}


def _active_kwargs(cap: ThinkingCapability, level: str) -> Dict[str, Any]:
    if cap.family == "anthropic_adaptive":
        return {"extra_body": {
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": level},
        }}
    if cap.family == "anthropic_legacy":
        return {
            "thinking": {
                "type": "enabled",
                "budget_tokens": _ANTHROPIC_BUDGET.get(level, 2000),
            },
            "temperature": 1,
        }
    if cap.family in {"openai_reasoning", "openai_generic", "gemini_25", "gemini_3", "gemini_4", "gemini_4_helium"}:
        return {"extra_body": {"reasoning_effort": level}}
    if cap.family == "deepseek":
        return {"extra_body": {
            "thinking": {"type": "enabled"},
            "reasoning_effort": _DEEPSEEK_EFFORT.get(level, "high"),
        }}
    if cap.family == "moonshot_k3":
        return {"extra_body": {"reasoning_effort": level}}
    if cap.family == "moonshot_legacy":
        return {"extra_body": {
            "thinking": {"type": "enabled"},
            "reasoning_effort": _DEEPSEEK_EFFORT.get(level, "high"),
        }}
    return {}


def build_thinking_plan(
    provider: Any,
    model: Any,
    config_effort: Any,
    requested_effort: Any = None,
) -> ThinkingPlan:
    """Resolve provider payload, sampling policy, and output headroom."""
    cap = get_thinking_capability(provider, model)
    if cap is None:
        return ThinkingPlan(
            family="none",
            effort="none",
            active=False,
            kwargs={},
            sampling="keep",
            min_output_tokens=0,
            mode="none",
        )

    effective = cap_effort(config_effort, requested_effort)
    if effective == "none":
        if cap.can_disable:
            return ThinkingPlan(
                family=cap.family,
                effort="none",
                active=False,
                kwargs=_disable_kwargs(cap),
                sampling="keep",
                min_output_tokens=0,
                mode=cap.mode,
            )
        level = cap.supported[0]
    else:
        level = _clamp_level(effective, cap.supported)

    return ThinkingPlan(
        family=cap.family,
        effort=level,
        active=True,
        kwargs=_active_kwargs(cap, level),
        sampling=cap.sampling,
        min_output_tokens=_MIN_OUTPUT_TOKENS.get(level, 0),
        mode=cap.mode,
    )


def effort_for_task(task: Any) -> str:
    """Choose an effort profile for a Task based on type and complexity."""
    if task is None:
        return TASK_EFFORT["task_standard"]

    raw_type = getattr(task, "task_type", None)
    task_type = str(getattr(raw_type, "value", raw_type) or "").strip().lower()
    if task_type in _HARD_TASK_TYPES:
        return TASK_EFFORT["task_hard"]
    if task_type in _SIMPLE_TASK_TYPES:
        return TASK_EFFORT["task_simple"]

    score = getattr(task, "complexity_score", None)
    try:
        score_int = int(score) if score is not None else None
    except (TypeError, ValueError):
        score_int = None
    if score_int is not None and score_int >= 7:
        return TASK_EFFORT["task_hard"]
    if score_int is not None and score_int <= 3:
        return TASK_EFFORT["task_simple"]
    return TASK_EFFORT["task_standard"]
