import pytest
from services.model_provider import (
    _resolve_thinking_kwargs,
    _enforce_anthropic_budget_max_tokens,
    _thinking_mode_from_kwargs,
    is_thinking_config,
    PROVIDER_THINKING,
)


class _Cfg:
    def __init__(self, provider, model, effort="none"):
        self.provider = provider
        self.default_model = model
        self.effort = effort


def test_none_is_noop():
    assert _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-4o", "none")) == {}


def test_unsupported_provider_hidden():
    # Cohere is not in the registry
    assert "COHERE" not in PROVIDER_THINKING
    assert _resolve_thinking_kwargs(_Cfg("COHERE", "command-r", "high")) == {}


def test_openai_effort():
    kw = _resolve_thinking_kwargs(_Cfg("OPENAI", "o4-mini", "high"))
    assert kw == {"extra_body": {"reasoning_effort": "high"}}


def test_openai_model_hint_misses():
    # gpt-4o is not a reasoning model
    assert _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-4o", "high")) == {}


def test_anthropic_budget_and_temp():
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-5", "xhigh"))
    assert kw["thinking"] == {"type": "enabled", "budget_tokens": 32000}
    assert kw["temperature"] == 1


def test_deepseek_both_params():
    kw = _resolve_thinking_kwargs(_Cfg("DEEPSEEK", "deepseek-reasoner", "medium"))
    assert kw["extra_body"]["thinking"] == {"type": "enabled"}
    assert kw["extra_body"]["reasoning_effort"] == "high"


def test_deepseek_disable_and_effort_mapping():
    kw = _resolve_thinking_kwargs(_Cfg("DEEPSEEK", "deepseek-v4-pro", "none"))
    assert kw == {"extra_body": {"thinking": {"type": "disabled"}}}
    kw = _resolve_thinking_kwargs(_Cfg("DEEPSEEK", "deepseek-v4-pro", "xhigh"))
    assert kw["extra_body"]["reasoning_effort"] == "high"
    kw = _resolve_thinking_kwargs(_Cfg("DEEPSEEK", "deepseek-v4-pro", "max"))
    assert kw["extra_body"]["reasoning_effort"] == "max"


def test_gemini_reasoning_effort_payload():
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-2.5-pro", "low"))
    assert kw == {"extra_body": {"reasoning_effort": "low"}}
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-2.5-pro", "none"))
    assert kw == {"extra_body": {"reasoning_effort": "none"}}
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-4-carbon", "none"))
    assert kw == {"extra_body": {"reasoning_effort": "low"}}
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-helium", "xhigh"))
    assert kw == {"extra_body": {"reasoning_effort": "xhigh"}}
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-3-flash", "xhigh"))
    assert kw == {"extra_body": {"reasoning_effort": "high"}}


def test_moonshot_k3_reasoning_effort_only():
    kw = _resolve_thinking_kwargs(_Cfg("MOONSHOT", "kimi-k3.2-flash", "high"))
    assert kw == {"extra_body": {"reasoning_effort": "high"}}
    assert "thinking" not in kw["extra_body"]
    kw = _resolve_thinking_kwargs(_Cfg("MOONSHOT", "kimi-k3", "none"))
    assert kw == {"extra_body": {"reasoning_effort": "low"}}
    kw = _resolve_thinking_kwargs(_Cfg("MOONSHOT", "kimi-k3", "xhigh"))
    assert kw == {"extra_body": {"reasoning_effort": "high"}}


def test_local_hint_misses():
    assert _resolve_thinking_kwargs(_Cfg("LOCAL", "llama3.1", "high")) == {}


def test_anthropic_non_thinking_model_is_noop():
    # claude-3-5-sonnet does not support extended thinking -> must yield {}
    assert _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-3-5-sonnet", "high")) == {}


def test_gemini_non_thinking_model_is_noop():
    # gemini-1.5-flash does not support extended thinking -> must yield {}
    assert _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-1.5-flash", "high")) == {}


def test_anthropic_thinking_model_still_gated():
    # claude-opus-4-5 DOES support extended thinking -> must still emit kwargs
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-5", "high"))
    assert kw["thinking"] == {"type": "enabled", "budget_tokens": 16000}
    assert kw["temperature"] == 1


def test_gemini_thinking_model_still_gated():
    # gemini-2.5-flash DOES support extended thinking -> must still emit kwargs
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-2.5-flash", "low"))
    assert kw == {"extra_body": {"reasoning_effort": "low"}}


def test_anthropic_new_generation_fable5():
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-fable-5", "high"))
    assert kw["extra_body"]["thinking"] == {"type": "adaptive"}
    assert kw["extra_body"]["output_config"] == {"effort": "high"}


def test_anthropic_new_generation_opus48():
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-8", "high"))
    assert kw["extra_body"]["thinking"] == {"type": "adaptive"}
    assert kw["extra_body"]["output_config"] == {"effort": "high"}


def test_anthropic_new_generation_sonnet5():
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-sonnet-5", "high"))
    assert kw["extra_body"]["thinking"] == {"type": "adaptive"}
    assert kw["extra_body"]["output_config"] == {"effort": "high"}


def test_anthropic_adaptive_effort_levels():
    for effort, level in [("low", "low"), ("medium", "medium"), ("high", "high"), ("xhigh", "xhigh"), ("max", "max")]:
        kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-8", effort))
        assert kw["extra_body"]["output_config"] == {"effort": level}


def test_anthropic_adaptive_none_sends_disable():
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-8", "none"))
    assert kw == {"extra_body": {"thinking": {"type": "disabled"}}}


def test_anthropic_46_clamps_xhigh_to_high():
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-6", "xhigh"))
    assert kw["extra_body"]["output_config"] == {"effort": "high"}
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-6", "max"))
    assert kw["extra_body"]["output_config"] == {"effort": "max"}


def test_anthropic_legacy_still_budget():
    # opus-4-5 / haiku-4-5 are legacy -> manual budget_tokens, not adaptive
    kw = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-opus-4-5", "high"))
    assert kw["thinking"] == {"type": "enabled", "budget_tokens": 16000}
    assert kw["temperature"] == 1
    kw2 = _resolve_thinking_kwargs(_Cfg("ANTHROPIC", "claude-haiku-4-5", "xhigh"))
    assert kw2["thinking"] == {"type": "enabled", "budget_tokens": 32000}


def test_gemini_new_generation_35_uses_reasoning_effort():
    kw = _resolve_thinking_kwargs(_Cfg("GEMINI", "gemini-3.5-pro", "low"))
    assert kw == {"extra_body": {"reasoning_effort": "low"}}


def test_enforce_max_tokens_bumps_when_below_budget():
    ck = {"thinking": {"type": "enabled", "budget_tokens": 32000}, "max_tokens": 4000}
    _enforce_anthropic_budget_max_tokens(ck)
    assert ck["max_tokens"] == 34048  # 32000 + 2048


def test_enforce_max_tokens_keeps_larger_value():
    ck = {"thinking": {"type": "enabled", "budget_tokens": 2000}, "max_tokens": 8000}
    _enforce_anthropic_budget_max_tokens(ck)
    assert ck["max_tokens"] == 8000


def test_enforce_max_tokens_noop_without_budget():
    ck = {"max_tokens": 4000}
    _enforce_anthropic_budget_max_tokens(ck)
    assert ck["max_tokens"] == 4000


def test_openai_xhigh_maps_to_xhigh():
    kw = _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-6.3-astra", "xhigh"))
    assert kw["extra_body"]["reasoning_effort"] == "xhigh"


def test_openai_max_clamps_to_xhigh_and_none_to_low():
    kw = _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-6.3-astra", "max"))
    assert kw == {"extra_body": {"reasoning_effort": "xhigh"}}
    kw = _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-6.3-astra", "none"))
    assert kw == {"extra_body": {"reasoning_effort": "low"}}


def test_openai_gpt5_xhigh_clamps_high():
    kw = _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-5.6", "xhigh"))
    assert kw == {"extra_body": {"reasoning_effort": "high"}}


def test_config_effort_caps_per_call_override():
    kw = _resolve_thinking_kwargs(_Cfg("OPENAI", "gpt-6.3-astra", "medium"), "xhigh")
    assert kw == {"extra_body": {"reasoning_effort": "medium"}}


def test_is_thinking_config_uses_active_plan():
    assert is_thinking_config(_Cfg("ANTHROPIC", "claude-opus-4-8", "high")) is True
    assert is_thinking_config(_Cfg("ANTHROPIC", "claude-opus-4-8", "none")) is False
    assert is_thinking_config(_Cfg("OPENAI", "gpt-4o", "high")) is False


def test_thinking_mode_labels():
    assert _thinking_mode_from_kwargs({}) == "none"
    assert _thinking_mode_from_kwargs({"thinking": {"type": "enabled", "budget_tokens": 8000}}) == "budget"
    assert _thinking_mode_from_kwargs({"extra_body": {"thinking": {"type": "adaptive"}, "output_config": {"effort": "high"}}}) == "adaptive"
    assert _thinking_mode_from_kwargs({"extra_body": {"reasoning_effort": "high"}}) == "openai"
    assert _thinking_mode_from_kwargs({"extra_body": {"thinkingConfig": {"thinkingBudget": 1024}}}) == "gemini"
    assert _thinking_mode_from_kwargs({"extra_body": {"thinking": {"type": "enabled"}, "reasoning_effort": "medium"}}) == "deepseek"
    assert _thinking_mode_from_kwargs({"extra_body": {"thinking": {"type": "disabled"}}}) == "disabled"
    assert _thinking_mode_from_kwargs({"extra_body": {"reasoning_effort": "none"}}) == "disabled"
