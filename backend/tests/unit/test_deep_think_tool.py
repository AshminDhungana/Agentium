"""
Tests for deep_think_tool unified provider routing.
"""
import asyncio
from unittest.mock import MagicMock

import pytest

from backend.models.entities.user_config import ProviderType
from backend.tools.deep_think_tool import deep_think_tool


def asyncio_run(coro):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


class FakeConfig:
    def __init__(self, provider, default_model, effort="high", priority=1, is_default=False):
        self.provider = provider
        self.default_model = default_model
        self.effort = effort
        self.priority = priority
        self.is_default = is_default
        self.max_tokens = 4096


def _mock_db(configs):
    db = MagicMock()
    q = db.query.return_value
    q.filter.return_value = q
    q.order_by.return_value = q
    q.all.return_value = configs
    return db


def test_deep_think_no_config():
    result = asyncio_run(deep_think_tool.execute(
        problem="What is 2+2?",
        context=None,
        db=None,
        agent_id="30001",
    ))
    assert result["status"] == "success"
    assert result["provider_path"] == "no_config"
    assert "thinking" in result["thinking_text"].lower()


def test_deep_think_no_action():
    result = asyncio_run(deep_think_tool.execute(problem="test problem", db=None))
    assert result["status"] == "success"
    assert result["provider_path"] == "no_config"
    assert "thinking" in result["thinking_text"].lower()


def test_pick_configs_uses_real_columns():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from backend.models.entities.base import Base
    from backend.models.entities.user_config import ConnectionStatus, UserModelConfig

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=[UserModelConfig.__table__])
    session = sessionmaker(bind=engine)()
    try:
        session.add_all([
            UserModelConfig(
                provider=ProviderType.ANTHROPIC,
                config_name="active",
                default_model="claude-opus-5-6",
                status=ConnectionStatus.ACTIVE,
                priority=2,
            ),
            UserModelConfig(
                provider=ProviderType.OPENAI,
                config_name="inactive",
                default_model="gpt-4o",
                status=ConnectionStatus.ERROR,
                priority=1,
            ),
        ])
        session.commit()

        configs = deep_think_tool._pick_configs(session)
        assert [cfg.config_name for cfg in configs] == ["active"]
    finally:
        session.close()


def test_deep_think_native_path_uses_provider(monkeypatch):
    import backend.services.model_provider as mp

    captured = {}

    class FakeProvider:
        def __init__(self, config):
            self.config = config

        async def generate(self, **kwargs):
            captured.update(kwargs)
            return {
                "content": "answer",
                "thinking_text": "reasoning",
                "model": "claude-opus-5-6",
                "tokens_used": 42,
            }

    monkeypatch.setitem(mp.PROVIDERS, ProviderType.ANTHROPIC, FakeProvider)
    cfg = FakeConfig(ProviderType.ANTHROPIC, "claude-opus-5-6", effort="high")
    db = _mock_db([cfg])

    result = asyncio_run(deep_think_tool.execute(
        problem="Why is the sky blue?",
        context="Science",
        db=db,
        agent_id="00001",
    ))
    assert result["status"] == "success"
    assert result["provider_path"] == "anthropic_native"
    assert result["conclusion"] == "answer"
    assert result["thinking_text"] == "reasoning"
    assert result["model_used"] == "claude-opus-5-6"
    assert result["tokens_used"] == 42
    assert captured["thinking_effort"] == "high"


def test_deep_think_native_capable_config_with_none_ceiling_uses_cot(monkeypatch):
    import backend.services.model_provider as mp

    captured = {}

    class FakeProvider:
        def __init__(self, config):
            self.config = config

        async def generate(self, **kwargs):
            captured.update(kwargs)
            return {
                "content": "<thinking>reasoning</thinking>final",
                "model": "claude-opus-5-6",
                "tokens_used": 10,
            }

    monkeypatch.setitem(mp.PROVIDERS, ProviderType.ANTHROPIC, FakeProvider)
    cfg = FakeConfig(ProviderType.ANTHROPIC, "claude-opus-5-6", effort="none")
    db = _mock_db([cfg])

    result = asyncio_run(deep_think_tool.execute(problem="test", db=db))
    assert result["provider_path"] == "cot_prompt"
    assert result["conclusion"] == "final"
    assert captured.get("thinking_effort") == "none"


def test_deep_think_cot_fallback_uses_provider(monkeypatch):
    import backend.services.model_provider as mp

    captured = {}

    class FakeProvider:
        def __init__(self, config):
            self.config = config

        async def generate(self, **kwargs):
            captured.update(kwargs)
            return {
                "content": "<thinking>2+2 is 4</thinking>The answer is 4.",
                "model": "gpt-4o",
                "tokens_used": 150,
            }

    monkeypatch.setitem(mp.PROVIDERS, ProviderType.OPENAI, FakeProvider)
    cfg = FakeConfig(ProviderType.OPENAI, "gpt-4o", effort="none")
    db = _mock_db([cfg])

    result = asyncio_run(deep_think_tool.execute(
        problem="What is 2+2?",
        db=db,
        agent_id="00001",
    ))
    assert result["status"] == "success"
    assert result["provider_path"] == "cot_prompt"
    assert result["conclusion"] == "The answer is 4."
    assert result["thinking_text"] == "2+2 is 4"
    assert captured.get("thinking_effort", "none") == "none"


def test_deep_think_db_error_falls_back_no_config():
    db = MagicMock()
    db.query.side_effect = RuntimeError("db down")

    result = asyncio_run(deep_think_tool.execute(problem="test", db=db))
    assert result["status"] == "success"
    assert result["provider_path"] == "no_config"
