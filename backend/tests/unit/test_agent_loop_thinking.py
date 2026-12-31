import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from services import model_provider as mp


class _ThinkConfig:
    """Minimal UserModelConfig stand-in for provider construction.

    `provider` is a plain string (the enum *value*) to mirror a DB-loaded
    UserModelConfig at runtime, where SQLAlchemy stores the ProviderType as its
    string value. The str-enum comparison in BaseModelProvider.__init__ then
    treats it as equal to ProviderType.<X>.
    """
    def __init__(self, provider, model, effort="none", max_tokens=4000):
        self.id = "cfg-test"
        self.provider = provider
        self.default_model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.temperature = 0.7
        self.top_p = 1.0
        self.timeout_seconds = 60
        self.max_concurrent_requests = 10
        self.requests_per_minute = 60
        self.api_key_encrypted = None
        self.api_base_url = None
        self.base_url = None
        self.local_server_url = None

    def requires_api_key(self):
        return False

    def get_effective_base_url(self):
        # Mirror UserModelConfig default-base-URL lookup so providers that are
        # not in _REQUIRES_EXPLICIT_BASE_URL resolve to a non-None URL (avoids
        # the "no base URL" guard) without any network access.
        from backend.models.entities.user_config import UserModelConfig
        if self.provider in {p.value for p in UserModelConfig._REQUIRES_EXPLICIT_BASE_URL}:
            return None
        return UserModelConfig._DEFAULT_BASE_URLS.get(self.provider, "https://api.openai.com/v1")


@pytest.fixture
def mock_client(monkeypatch):
    client = MagicMock()
    client.messages.create = AsyncMock(return_value=SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text="answer")],
        usage=SimpleNamespace(input_tokens=10, output_tokens=20),
        model="claude-opus-4-8",
    ))
    client.chat.completions.create = AsyncMock(return_value=SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content="answer", tool_calls=None),
            finish_reason="stop",
        )],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=20),
        model="gpt-6.3-astra",
    ))
    monkeypatch.setattr(mp, "_get_cached_sdk_client", lambda *a, **k: client)
    # Rate limiter + header hooks are no-ops in the unit harness.
    monkeypatch.setattr(mp.provider_rate_limiter, "acquire_concurrency", AsyncMock())
    monkeypatch.setattr(mp.provider_rate_limiter, "release_concurrency", AsyncMock())
    monkeypatch.setattr(mp.provider_rate_limiter, "acquire", AsyncMock())
    monkeypatch.setattr(mp, "_record_provider_headers", AsyncMock())
    return client


async def _run(provider, config, **call_kwargs):
    prov = provider(config)
    return await prov.generate_with_tools(
        system_prompt="sys",
        messages=[{"role": "user", "content": "hi"}],
        tools=[],
        tool_executor=AsyncMock(return_value="{}"),
        max_iterations=1,
        agentium_id="test",
        **call_kwargs,
    )


def test_anthropic_adaptive_forwarded(mock_client):
    asyncio.run(_run(mp.AnthropicProvider, _ThinkConfig("ANTHROPIC", "claude-opus-4-8", "high")))
    kwargs = mock_client.messages.create.call_args.kwargs
    assert kwargs["extra_body"]["thinking"] == {"type": "adaptive"}
    assert kwargs["extra_body"]["output_config"] == {"effort": "high"}
    assert kwargs["temperature"] == 1


def test_anthropic_legacy_budget_forwarded(mock_client):
    asyncio.run(_run(mp.AnthropicProvider, _ThinkConfig("ANTHROPIC", "claude-opus-4-5", "high")))
    kwargs = mock_client.messages.create.call_args.kwargs
    assert kwargs["thinking"] == {"type": "enabled", "budget_tokens": 16000}
    assert kwargs["max_tokens"] >= 16000 + 2048  # guard applied
    assert kwargs["temperature"] == 1


def test_anthropic_none_forwards_disabled_payload(mock_client):
    asyncio.run(_run(mp.AnthropicProvider, _ThinkConfig("ANTHROPIC", "claude-opus-4-8", "none")))
    kwargs = mock_client.messages.create.call_args.kwargs
    assert kwargs["extra_body"]["thinking"] == {"type": "disabled"}
    assert "thinking" not in kwargs


def test_openai_reasoning_effort_forwarded(mock_client):
    asyncio.run(_run(mp.OpenAICompatibleProvider, _ThinkConfig("OPENAI", "gpt-6.3-astra", "xhigh")))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["extra_body"]["reasoning_effort"] == "xhigh"


def test_thinking_effort_override_below_ceiling(mock_client):
    asyncio.run(_run(
        mp.OpenAICompatibleProvider,
        _ThinkConfig("OPENAI", "gpt-6.3-astra", "high"),
        thinking_effort="low",
    ))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["extra_body"]["reasoning_effort"] == "low"


def test_thinking_effort_override_capped_by_ceiling(mock_client):
    asyncio.run(_run(
        mp.OpenAICompatibleProvider,
        _ThinkConfig("OPENAI", "gpt-6.3-astra", "low"),
        thinking_effort="high",
    ))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["extra_body"]["reasoning_effort"] == "low"


def test_openai_reasoning_strips_sampling_params(mock_client):
    asyncio.run(_run(mp.OpenAICompatibleProvider, _ThinkConfig("OPENAI", "gpt-6.3-astra", "high")))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert "temperature" not in kwargs
    assert "top_p" not in kwargs


def test_deepseek_reasoning_strips_sampling_params(mock_client):
    asyncio.run(_run(mp.OpenAICompatibleProvider, _ThinkConfig("DEEPSEEK", "deepseek-v4-pro", "high")))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["extra_body"]["thinking"] == {"type": "enabled"}
    assert kwargs["extra_body"]["reasoning_effort"] == "high"
    assert "temperature" not in kwargs
    assert "top_p" not in kwargs


def test_moonshot_k3_sets_temperature_one(mock_client):
    asyncio.run(_run(mp.OpenAICompatibleProvider, _ThinkConfig("MOONSHOT", "kimi-k3.2-flash", "high")))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["extra_body"]["reasoning_effort"] == "high"
    assert "thinking" not in kwargs["extra_body"]
    assert kwargs["temperature"] == 1


def test_max_tokens_floor_for_reasoning(mock_client):
    asyncio.run(_run(
        mp.OpenAICompatibleProvider,
        _ThinkConfig("OPENAI", "gpt-6.3-astra", "high"),
        max_tokens=600,
    ))
    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["max_tokens"] >= 4096


def test_anthropic_generate_skips_thinking_block_for_content(mock_client):
    mock_client.messages.create = AsyncMock(return_value=SimpleNamespace(
        stop_reason="end_turn",
        content=[
            SimpleNamespace(type="thinking", thinking="secret"),
            SimpleNamespace(type="text", text="answer"),
        ],
        usage=SimpleNamespace(input_tokens=10, output_tokens=20),
        model="claude-opus-4-8",
    ))
    provider = mp.AnthropicProvider(_ThinkConfig("ANTHROPIC", "claude-opus-4-8", "high"))
    result = asyncio.run(provider.generate("sys", "hi"))
    assert result["content"] == "answer"
    assert result["thinking_text"] == "secret"


def test_anthropic_generate_with_tools_preserves_thinking_blocks_in_history(mock_client):
    thinking_block = SimpleNamespace(type="thinking", thinking="plan")
    tool_block = SimpleNamespace(type="tool_use", id="tu1", name="lookup", input={"q": "x"})
    mock_client.messages.create = AsyncMock(side_effect=[
        SimpleNamespace(
            stop_reason="tool_use",
            content=[thinking_block, tool_block],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
            model="claude-opus-4-8",
        ),
        SimpleNamespace(
            stop_reason="end_turn",
            content=[SimpleNamespace(type="text", text="done")],
            usage=SimpleNamespace(input_tokens=8, output_tokens=4),
            model="claude-opus-4-8",
        ),
    ])
    provider = mp.AnthropicProvider(_ThinkConfig("ANTHROPIC", "claude-opus-4-8", "high"))
    result = asyncio.run(provider.generate_with_tools(
        system_prompt="sys",
        messages=[{"role": "user", "content": "hi"}],
        tools=[{"name": "lookup", "input_schema": {}}],
        tool_executor=AsyncMock(return_value="ok"),
        max_iterations=2,
        agentium_id="test",
    ))
    assert result["content"] == "done"
    assert result["thinking_text"] == "plan"
    second_messages = mock_client.messages.create.call_args_list[1].kwargs["messages"]
    assistant_turn = next(m for m in second_messages if m.get("role") == "assistant")
    assert thinking_block in assistant_turn["content"]
    assert tool_block in assistant_turn["content"]


def test_local_fallback_receives_thinking_plan(mock_client, monkeypatch):
    provider = mp.LocalProvider(_ThinkConfig("LOCAL", "deepseek-r1", "high"))
    captured = {}

    async def fake_fallback(system_prompt, user_message, kwargs, plan):
        captured["plan"] = plan
        captured["kwargs"] = kwargs
        return {"content": "fallback", "tokens_used": 1, "model": "deepseek-r1"}

    monkeypatch.setattr(provider, "_fallback_local_generate", fake_fallback)
    mock_client.chat.completions.create = AsyncMock(side_effect=RuntimeError("offline"))
    result = asyncio.run(provider.generate("sys", "hi"))
    assert result["content"] == "fallback"
    assert captured["plan"].active is True
    assert captured["plan"].kwargs["extra_body"]["reasoning_effort"] == "high"


def test_local_raw_fallback_sets_think_true(monkeypatch):
    import aiohttp

    captured = {}

    class FakeResponse:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def json(self):
            return {"response": "ok", "eval_count": 5, "prompt_eval_count": 3}

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def post(self, url, json=None):
            captured["json"] = json
            return FakeResponse()

    monkeypatch.setattr(aiohttp, "ClientSession", FakeSession)
    provider = mp.LocalProvider(_ThinkConfig("LOCAL", "deepseek-r1", "high"))
    plan = provider._resolve_thinking_plan()
    result = asyncio.run(provider._fallback_local_generate("sys", "hi", {}, plan))
    assert result["content"] == "ok"
    assert captured["json"]["think"] is True


def test_openai_generate_returns_reasoning_content(mock_client):
    mock_client.chat.completions.create = AsyncMock(return_value=SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content="answer", reasoning_content="because", tool_calls=None),
            finish_reason="stop",
        )],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=20),
        model="gpt-6.3-astra",
    ))
    provider = mp.OpenAICompatibleProvider(_ThinkConfig("OPENAI", "gpt-6.3-astra", "high"))
    result = asyncio.run(provider.generate("sys", "hi"))
    assert result["content"] == "answer"
    assert result["thinking_text"] == "because"

def test_openai_tool_loop_roundtrips_reasoning_content(mock_client):
    from types import SimpleNamespace

    tc = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(name="lookup", arguments='{"q":"x"}'),
    )
    first = SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content=None, tool_calls=[tc], reasoning_content="step 1 plan"),
            finish_reason="tool_calls",
        )],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        model="deepseek-v4-pro",
    )
    second = SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content="done", tool_calls=None, reasoning_content="step 2"),
            finish_reason="stop",
        )],
        usage=SimpleNamespace(prompt_tokens=8, completion_tokens=4),
        model="deepseek-v4-pro",
    )
    mock_client.chat.completions.create = AsyncMock(side_effect=[first, second])
    provider = mp.OpenAICompatibleProvider(_ThinkConfig("DEEPSEEK", "deepseek-v4-pro", "high"))
    result = asyncio.run(provider.generate_with_tools(
        system_prompt="sys",
        messages=[{"role": "user", "content": "hi"}],
        tools=[{"type": "function", "function": {"name": "lookup"}}],
        tool_executor=AsyncMock(return_value="ok"),
        max_iterations=3,
        agentium_id="test",
    ))
    assert result["content"] == "done"
    second_messages = mock_client.chat.completions.create.call_args_list[1].kwargs["messages"]
    assistant = next(m for m in second_messages if m.get("role") == "assistant")
    assert assistant["reasoning_content"] == "step 1 plan"
    assert any(m.get("role") == "tool" for m in second_messages)
    assistant_turns = [m for m in result["messages"] if m.get("role") == "assistant"]
    assert assistant_turns[0]["reasoning_content"] == "step 1 plan"


def test_stream_assembly_collects_reasoning_content():
    async def chunks():
        for delta in (
            SimpleNamespace(content=None, reasoning_content="think ", tool_calls=None),
            SimpleNamespace(content=None, reasoning_content="more", tool_calls=None),
            SimpleNamespace(content="answer", reasoning_content=None, tool_calls=None),
        ):
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=delta, finish_reason=None)],
                usage=None,
            )

    provider = mp.OpenAICompatibleProvider(_ThinkConfig("DEEPSEEK", "deepseek-v4-pro", "high"))
    msg, usage, finish = asyncio.run(provider._assemble_stream_turn(chunks(), None, None))
    assert msg["content"] == "answer"
    assert msg["reasoning_content"] == "think more"
