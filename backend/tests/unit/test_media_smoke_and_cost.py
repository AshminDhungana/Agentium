"""Tests for media smoke endpoints and atomic media cost tracking (Section 24.1.4)."""
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.routes.models import router as models_router
from backend.models.database import get_db
from backend.models.entities.user_config import (
    ModelUsageLog,
    ProviderType,
    UserModelConfig,
)
from backend.services.model_provider import (
    ModelService,
    calculate_media_cost,
    log_media_usage,
)


def _make_app(fake_db=None):
    app = FastAPI()
    app.include_router(models_router)

    def _override_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_db
    return app


def test_test_video_rejects_text_only_provider():
    client = TestClient(_make_app())
    resp = client.post(
        "/models/test-video",
        json={"provider": "ANTHROPIC", "api_key": "sk-test"},
    )
    assert resp.status_code == 400


def test_test_video_smoke_endpoint_calls_video_probe(monkeypatch):
    async def fake_probe(provider, api_key, base_url):
        assert provider == ProviderType.LUMA
        return {"success": True, "message": "ok", "latency_ms": 42}

    monkeypatch.setattr(ModelService, "_test_video_provider", staticmethod(fake_probe))

    client = TestClient(_make_app())
    resp = client.post(
        "/models/test-video",
        json={
            "provider": "luma",
            "api_key": "luma-test",
            "duration_seconds": 5.0,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["provider"] == "luma"
    assert body["modality"] == "video"
    assert body["duration_seconds"] == 5.0
    assert body["latency_ms"] >= 0


def test_test_audio_rejects_video_only_provider():
    client = TestClient(_make_app())
    resp = client.post(
        "/models/test-audio",
        json={"provider": "luma", "api_key": "luma-test"},
    )
    assert resp.status_code == 400


def test_test_audio_smoke_endpoint_calls_audio_probe(monkeypatch):
    async def fake_probe(provider, api_key, base_url, local_server_url):
        assert provider == ProviderType.ELEVENLABS
        return {"success": True, "message": "ok", "latency_ms": 18}

    monkeypatch.setattr(ModelService, "_test_audio_provider", staticmethod(fake_probe))

    client = TestClient(_make_app())
    resp = client.post(
        "/models/test-audio",
        json={
            "provider": "elevenlabs",
            "api_key": "el-test",
            "duration_seconds": 3.5,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["provider"] == "elevenlabs"
    assert body["modality"] == "audio"
    assert body["duration_seconds"] == 3.5


def test_calculate_media_cost_per_second_and_per_minute():
    cost_sec, rate_sec = calculate_media_cost(
        model_name="ray-2",
        provider=ProviderType.LUMA,
        duration_seconds=5.0,
        unit_rate=0.10,
        unit="second",
    )
    assert cost_sec == pytest.approx(0.50)
    assert rate_sec == pytest.approx(0.10)

    cost_min, rate_min = calculate_media_cost(
        model_name="tts-1",
        provider=ProviderType.OPENAI_TTS,
        duration_seconds=90.0,
        unit_rate=0.06,
        unit="minute",
    )
    assert cost_min == pytest.approx(0.09)
    assert rate_min == pytest.approx(0.06)


def test_calculate_media_cost_free_providers_zero():
    for prov in (ProviderType.EDGE_TTS, ProviderType.KOKORO, ProviderType.COMFYUI_LOCAL):
        cost, rate = calculate_media_cost("any", prov, duration_seconds=12.0, unit_rate=0.5)
        assert cost == 0.0
        assert rate == 0.0


def test_log_media_usage_records_log_and_atomic_spend_without_increment_usage(monkeypatch):
    fake_db = MagicMock()
    added_rows = []
    fake_db.add.side_effect = added_rows.append

    config = UserModelConfig(
        id="cfg-1",
        provider=ProviderType.LUMA,
        config_name="Luma Prod",
        default_model="ray-2",
    )
    increment_spy = MagicMock()
    config.increment_usage = increment_spy

    spend_calls = []

    def fake_record_spend(key_id, cost_usd, tokens_used=0, db=None):
        spend_calls.append((key_id, cost_usd, tokens_used, db))
        return {"current_spend_usd": cost_usd, "budget_exceeded": False}

    from backend.services.api_key_manager import api_key_manager
    monkeypatch.setattr(api_key_manager, "record_spend", fake_record_spend)

    out = log_media_usage(
        config,
        model_used="ray-2",
        modality="video",
        duration_seconds=6.0,
        unit_rate=0.08,
        unit="second",
        latency_ms=1200,
        success=True,
        agentium_id="30001",
        db=fake_db,
    )

    assert out["cost_usd"] == pytest.approx(0.48)
    assert out["unit_rate"] == pytest.approx(0.08)
    assert increment_spy.call_count == 0
    assert spend_calls == [("cfg-1", 0.48, 0, fake_db)]

    usage_rows = [r for r in added_rows if isinstance(r, ModelUsageLog)]
    assert len(usage_rows) == 1
    row = usage_rows[0]
    assert row.cost_usd == pytest.approx(0.48)
    assert row.request_type == "video"
    assert row.request_metadata["duration_seconds"] == 6.0
    assert row.request_metadata["unit_rate"] == 0.08
    assert row.request_metadata["unit"] == "second"
    assert row.request_metadata["modality"] == "video"


def test_test_video_smoke_with_config_id_decrypts_key_and_marks_tested(monkeypatch):
    from backend.core import security

    cfg = UserModelConfig(
        id="cfg-vid-1",
        provider=ProviderType.RUNWAY,
        config_name="Runway Studio",
        default_model="gen-3-alpha",
        api_key_encrypted="enc-rw-key",
    )
    fake_db = MagicMock()
    fake_db.query.return_value.filter_by.return_value.first.return_value = cfg

    monkeypatch.setattr(security, "decrypt_api_key", lambda v: "raw-rw-key")
    import backend.api.routes.models as models_route
    monkeypatch.setattr(models_route, "decrypt_api_key", lambda v: "raw-rw-key")

    async def fake_probe(provider, api_key, base_url):
        assert provider == ProviderType.RUNWAY
        assert api_key == "raw-rw-key"
        return {"success": True, "message": "connected", "latency_ms": 25}

    monkeypatch.setattr(ModelService, "_test_video_provider", staticmethod(fake_probe))

    client = TestClient(_make_app(fake_db=fake_db))
    resp = client.post("/models/test-video", json={"config_id": "cfg-vid-1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["model"] == "gen-3-alpha"
    assert cfg.last_tested_at is not None
    assert fake_db.commit.called


def test_test_audio_smoke_unknown_config_id_returns_404():
    fake_db = MagicMock()
    fake_db.query.return_value.filter_by.return_value.first.return_value = None

    client = TestClient(_make_app(fake_db=fake_db))
    resp = client.post("/models/test-audio", json={"config_id": "missing-id"})
    assert resp.status_code == 404


def test_validate_provider_config_handles_dict_pricing(monkeypatch):
    async def fake_validate(**kwargs):
        return {
            "valid": True,
            "credential_test": {"success": True, "message": "ok", "latency_ms": 10},
            "models": ["gpt-4o"],
            "pricing": {
                "gpt-4o": {"input_per_1m": 2.5, "output_per_1m": 10.0},
                "free-model": None,
            },
            "modalities": ["text"],
            "supports_text": True,
            "supports_video": False,
            "supports_audio": False,
            "supports_image": False,
            "supports_native_audio": False,
        }

    monkeypatch.setattr(
        ModelService,
        "validate_provider_config",
        staticmethod(lambda *args, **kwargs: fake_validate()),
    )

    client = TestClient(_make_app())
    resp = client.post(
        "/models/providers/validate-config",
        json={"provider": "openai", "api_key": "sk-test"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["pricing"]["gpt-4o"] == {"input_per_1m": 2.5, "output_per_1m": 10.0}
    assert body["pricing"]["free-model"] is None
