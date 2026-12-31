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
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-8", "xhigh", "xhigh")
    assert plan.active is True
    assert plan.kwargs["extra_body"]["thinking"] == {"type": "adaptive"}
    assert plan.kwargs["extra_body"]["output_config"] == {"effort": "xhigh"}


def test_anthropic_46_clamps_xhigh_to_high_and_supports_max():
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-6", "xhigh", "xhigh")
    assert plan.kwargs["extra_body"]["output_config"] == {"effort": "high"}
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-6", "max", "max")
    assert plan.kwargs["extra_body"]["output_config"] == {"effort": "max"}


def test_anthropic_legacy_uses_budget_and_temperature():
    plan = build_thinking_plan("ANTHROPIC", "claude-opus-4-5", "high", "high")
    assert plan.kwargs["thinking"] == {"type": "enabled", "budget_tokens": 16000}
    assert plan.sampling == "temperature_one"


def test_openai_gpt6_and_o_series_clamp_levels():
    plan = build_thinking_plan("OPENAI", "gpt-6.3-astra", "max", "max")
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
    plan = build_thinking_plan("GEMINI", "gemini-3-flash", "xhigh", "xhigh")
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
    plan = build_thinking_plan("MOONSHOT", "kimi-k3", "xhigh", "xhigh")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "high"}}
    plan = build_thinking_plan("MOONSHOT", "kimi-k3", "high", "none")
    assert plan.kwargs == {"extra_body": {"reasoning_effort": "low"}}


def test_moonshot_legacy_kimi_gets_deepseek_style_payload():
    plan = build_thinking_plan("MOONSHOT", "kimi-k2", "high", "high")
    assert plan.family == "moonshot_legacy"
    assert plan.mode == "moonshot_legacy"
    assert plan.kwargs == {"extra_body": {
        "thinking": {"type": "enabled"}, "reasoning_effort": "high"}}
    plan = build_thinking_plan("MOONSHOT", "kimi-k2", "high", "none")
    assert plan.kwargs == {"extra_body": {"thinking": {"type": "disabled"}}}


def test_non_reasoning_moonshot_models_are_noop():
    assert is_thinking_supported("MOONSHOT", "moonshot-v1-8k") is False
    assert build_thinking_plan("MOONSHOT", "moonshot-v1-8k", "high", "high").kwargs == {}
    assert build_thinking_plan("MOONSHOT", "moonshot-v1-8k", "high", "none").kwargs == {}


def test_anthropic_model_names_tolerate_spaces():
    cap = get_thinking_capability("ANTHROPIC", "claude opus 5 6")
    assert cap is not None and cap.family == "anthropic_adaptive"
    plan = build_thinking_plan("ANTHROPIC", "claude opus 5 6", "xhigh", "xhigh")
    assert plan.kwargs["extra_body"]["output_config"]["effort"] == "xhigh"
    plan = build_thinking_plan("ANTHROPIC", "claude 3.7 sonnet", "high", "high")
    assert plan.family == "anthropic_legacy"


def test_non_reasoning_models_are_noop():
    assert is_thinking_supported("OPENAI", "gpt-4o") is False
    assert build_thinking_plan("OPENAI", "gpt-4o", "high", "high").kwargs == {}
    assert build_thinking_plan("COHERE", "command-r", "high", "high").kwargs == {}
    assert build_thinking_plan("OPENROUTER", "openai/gpt-6.3", "high", "high").kwargs == {}
    assert build_thinking_plan("OPENROUTER", "deepseek/deepseek-r1", "high", "high").kwargs == {}
    assert build_thinking_plan("XAI", "grok-4", "high", "high").kwargs == {}
    assert build_thinking_plan("XAI", "grok-3-thinking", "high", "high").kwargs == {}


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
