# Task 24.1.4 — Provider Validation, Smoke Endpoints & Atomic Media Cost Tracking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the remaining scope of TODO `24.1.4`: fix ElevenLabs and Runway credential probes, pin `edge-tts` in `backend/requirements.txt`, add `/models/test-video` and `/models/test-audio` smoke endpoints, and add per-second/minute media spend logging with atomic `APIKeyManager.record_spend()` without double-counting `increment_usage()`.

**Architecture:** All provider probe and media cost helpers stay in `backend/services/model_provider.py`, reusing `APIKeyManager.record_spend()` (`backend/services/api_key_manager.py`) as the single atomic SQL writer for `user_model_configs` counters. The two new smoke endpoints live alongside the existing `/providers/test-credentials` and `/providers/validate-config` routes in `backend/api/routes/models.py`.

**Tech Stack:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, `httpx`, `edge-tts`, `pytest`, `pytest-asyncio`.

## Global Constraints

- Scope is strictly the remaining items of `24.1.4` in [TODO.md](file:///e:/Ongoing%20Projects/Agentium/docs/documents/TODO.md#L1239).
- ElevenLabs credential probe must send `xi-api-key` header to `/v1/user` (not public `/v1/voices`).
- Runway credential probe must include `X-Runway-Version` header.
- `edge-tts` must be added to `backend/requirements.txt`.
- Add `POST /models/test-video` and `POST /models/test-audio` smoke endpoints in `backend/api/routes/models.py`.
- Log per-second/minute media spend in `ModelUsageLog.cost_usd` and `ModelUsageLog.request_metadata` (`duration_seconds`, `unit_rate`, `unit`, `modality`) alongside atomic `APIKeyManager.record_spend()` without double-counting `UserModelConfig.increment_usage()`.
- Already-committed work from `2b0327aa` (`/providers/test-credentials` and `/providers/validate-config`) stays intact.
- Shell is Windows PowerShell 5.1 (use `;` instead of `&&`).

## File Structure

| File | Responsibility |
| --- | --- |
| `backend/services/model_provider.py` | Fix ElevenLabs (`/user` + `xi-api-key`) and Runway (`X-Runway-Version`) probes, add `MEDIA_UNIT_RATES_PER_SECOND`, `calculate_media_cost()`, `log_media_usage()`, and remove double-counting in `BaseModelProvider._log_usage()` |
| `backend/services/api_key_manager.py` | Extend atomic `record_spend()` SQL UPDATE to also track `total_tokens` and `last_used_at` so it is the single atomic owner of rolling usage counters |
| `backend/api/routes/models.py` | Add `MediaSmokeTestRequest`, `MediaSmokeTestResponse`, `POST /models/test-video`, and `POST /models/test-audio` |
| `backend/requirements.txt` | Add pinned `edge-tts` under the `# VOICE` section |
| `backend/tests/unit/test_provider_credential_validation.py` | Update ElevenLabs/Runway probe tests to verify exact headers, URLs, and missing-key failure |
| `backend/tests/unit/test_media_smoke_and_cost.py` | Unit tests for `/models/test-video`, `/models/test-audio`, `calculate_media_cost()`, `log_media_usage()`, and no-double-count spend tracking |

---

### Task 1: Fix ElevenLabs & Runway Credential Probes and Pin `edge-tts`

**Files:**
- Modify: `backend/services/model_provider.py:3140-3160` and `backend/services/model_provider.py:3260-3280`
- Modify: `backend/requirements.txt:109-118`
- Test: `backend/tests/unit/test_provider_credential_validation.py`

**Interfaces:**
- Consumes: `ModelService._test_video_provider(provider, api_key, base_url)`, `ModelService._test_audio_provider(provider, api_key, base_url, local_server_url)`
- Produces: Same method signatures; ElevenLabs probe hits `{base_url}/user` with `{"xi-api-key": api_key, "Accept": "application/json"}` (failing immediately if `api_key` is missing); Runway probe sends `X-Runway-Version: 2024-11-06` header alongside `Authorization: Bearer {api_key}`.

- [ ] **Step 1: Write failing tests for ElevenLabs and Runway probes**

Add these tests inside `TestProviderCredentialValidation` in `backend/tests/unit/test_provider_credential_validation.py`:

```python
    @pytest.mark.asyncio
    async def test_elevenlabs_probe_uses_xi_api_key_and_user_endpoint(self, monkeypatch):
        """ElevenLabs probe must call /v1/user with xi-api-key (not public /v1/voices)."""
        captured = {}

        class FakeResponse:
            status_code = 200
            text = "{}"

        class FakeAsyncClient:
            def __init__(self, timeout=15.0, headers=None):
                captured["headers"] = headers or {}

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, **kwargs):
                captured["url"] = url
                return FakeResponse()

        import httpx
        monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

        result = await ModelService.test_provider_credentials(
            ProviderType.ELEVENLABS, api_key="el-test-key"
        )
        assert result["success"] is True
        assert captured["url"] == "https://api.elevenlabs.io/v1/user"
        assert captured["headers"].get("xi-api-key") == "el-test-key"
        assert "Authorization" not in captured["headers"]

    @pytest.mark.asyncio
    async def test_elevenlabs_probe_fails_without_api_key(self):
        """ElevenLabs probe must fail fast when no API key is supplied."""
        result = await ModelService.test_provider_credentials(ProviderType.ELEVENLABS)
        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_runway_probe_includes_version_header(self, monkeypatch):
        """Runway probe must include X-Runway-Version header."""
        captured = {}

        class FakeResponse:
            status_code = 200
            text = "{}"

        class FakeAsyncClient:
            def __init__(self, timeout=15.0, headers=None):
                captured["headers"] = headers or {}

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, **kwargs):
                captured["url"] = url
                return FakeResponse()

        import httpx
        monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

        result = await ModelService.test_provider_credentials(
            ProviderType.RUNWAY, api_key="rw-test-key"
        )
        assert result["success"] is True
        assert captured["headers"].get("Authorization") == "Bearer rw-test-key"
        assert captured["headers"].get("X-Runway-Version") == "2024-11-06"
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `pytest backend/tests/unit/test_provider_credential_validation.py -k "elevenlabs_probe or runway_probe" -v`
Expected: FAIL (`Authorization` used instead of `xi-api-key`, `/voices` instead of `/user`, missing `X-Runway-Version`).

- [ ] **Step 3: Update `_test_video_provider`, `_test_audio_provider`, and `backend/requirements.txt`**

In `backend/services/model_provider.py`, inside `_test_video_provider`, update the Runway branch:

```python
            elif provider == ProviderType.RUNWAY:
                # Runway requires X-Runway-Version on REST API calls
                headers["X-Runway-Version"] = "2024-11-06"
                test_url += "/models"
                async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
                    resp = await client.get(test_url)
```

In `backend/services/model_provider.py`, inside `_test_audio_provider`, update the ElevenLabs branch (failing fast without a key and switching to `xi-api-key` + `/user`):

```python
            # Other audio providers use standard API key auth (ElevenLabs uses xi-api-key)
            headers = {"Accept": "application/json"}
            if provider == ProviderType.ELEVENLABS:
                if not api_key:
                    return {"success": False, "error": "ElevenLabs API key is required"}
                headers["xi-api-key"] = api_key
            elif api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            test_url = base_url.rstrip('/')

            if provider == ProviderType.ELEVENLABS:
                # ElevenLabs /v1/voices is public; /v1/user requires a valid xi-api-key
                test_url += "/user"
                async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
                    resp = await client.get(test_url)
```

Update the two older ElevenLabs comments/assertions in `backend/tests/unit/test_provider_credential_validation.py` (`test_test_provider_credentials_audio_provider` and `test_validate_provider_config_audio_provider`) so they expect `success is False` / `valid is False` when no API key is passed.

In `backend/requirements.txt` under `# VOICE` (after `speechbrain==1.1.0`), add:

```text
edge-tts==7.2.7
```

- [ ] **Step 4: Run credential validation tests**

Run: `pytest backend/tests/unit/test_provider_credential_validation.py -v`
Expected: All tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/model_provider.py backend/requirements.txt backend/tests/unit/test_provider_credential_validation.py
git commit -m "fix(24.1.4): fix ElevenLabs/Runway credential probes and pin edge-tts"
```

---

### Task 2: Add `/models/test-video` and `/models/test-audio` Smoke Endpoints

**Files:**
- Modify: `backend/api/routes/models.py` (add request/response schemas near `TestResult` and two routes after `/providers/validate-config`)
- Test: `backend/tests/unit/test_media_smoke_and_cost.py`

**Interfaces:**
- Consumes: `ModelService._test_video_provider`, `ModelService._test_audio_provider`, `provider_supports_modality`, `decrypt_api_key`, `UserModelConfig.mark_tested`
- Produces:
  - `POST /models/test-video` (`MediaSmokeTestRequest` -> `MediaSmokeTestResponse`)
  - `POST /models/test-audio` (`MediaSmokeTestRequest` -> `MediaSmokeTestResponse`)

- [ ] **Step 1: Write failing tests for `/models/test-video` and `/models/test-audio`**

Create `backend/tests/unit/test_media_smoke_and_cost.py`:

```python
"""Tests for media smoke endpoints and atomic media cost tracking (Section 24.1.4)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.routes.models import router as models_router
from backend.models.database import get_db
from backend.models.entities.user_config import ProviderType
from backend.services.model_provider import ModelService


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest backend/tests/unit/test_media_smoke_and_cost.py -v`
Expected: FAIL with 404 (routes not yet defined).

- [ ] **Step 3: Implement schemas and routes in `backend/api/routes/models.py`**

Add near `TestResult` in `backend/api/routes/models.py`:

```python
class MediaSmokeTestRequest(BaseModel):
    """Request body for lightweight /models/test-video and /models/test-audio smoke tests."""
    config_id: Optional[str] = None
    provider: Optional[ProviderType] = None
    api_key: Optional[str] = None
    api_base_url: Optional[str] = None
    local_server_url: Optional[str] = None
    model: Optional[str] = None
    duration_seconds: Optional[float] = Field(default=None, gt=0)

    @field_validator('provider', mode='before')
    @classmethod
    def _normalize_provider(cls, v):
        return _coerce_provider_type(v)


class MediaSmokeTestResponse(TestResult):
    """Response for /models/test-video and /models/test-audio smoke endpoints."""
    provider: str
    modality: str
    duration_seconds: Optional[float] = None
```

Add helper and routes right after `validate_provider_config` in `backend/api/routes/models.py`:

```python
async def _run_media_smoke_test(
    request: MediaSmokeTestRequest,
    modality: str,
    db: Session,
    user_id: str,
) -> MediaSmokeTestResponse:
    import time

    config: Optional[UserModelConfig] = None
    if request.config_id:
        config = db.query(UserModelConfig).filter_by(
            id=request.config_id, user_id=user_id
        ).first()
        if not config:
            raise NotFoundError(error="Configuration not found", code="CONFIGURATION_NOT_FOUND")
        provider = config.provider
        api_key = decrypt_api_key(config.api_key_encrypted) if config.api_key_encrypted else None
        base_url = request.api_base_url or config.get_effective_base_url()
        local_url = request.local_server_url or config.local_server_url
        model_name = request.model or config.default_model
    else:
        if request.provider is None:
            raise BadRequestError(
                error="Either config_id or provider is required",
                code="MISSING_PROVIDER_OR_CONFIG",
            )
        provider = request.provider
        api_key = request.api_key
        base_url = request.api_base_url
        local_url = request.local_server_url
        defaults = MEDIA_PROVIDER_DEFAULT_MODELS.get(provider, [])
        model_name = request.model or (defaults[0] if defaults else None)

    if not provider_supports_modality(provider, modality):
        supported = ", ".join(get_provider_modalities(provider))
        raise BadRequestError(
            error=(
                f"Provider {provider.value} does not support modality "
                f"'{modality}' (supported: {supported})"
            ),
            code="INVALID_MODALITY",
        )

    start = time.monotonic()
    if modality == "video":
        result = await ModelService._test_video_provider(provider, api_key, base_url)
    else:
        result = await ModelService._test_audio_provider(provider, api_key, base_url, local_url)
    elapsed_ms = int((time.monotonic() - start) * 1000)

    success = bool(result.get("success", False))
    error = result.get("error")
    if config is not None:
        config.mark_tested(success, error=error)
        db.commit()

    return MediaSmokeTestResponse(
        success=success,
        message=result.get("message", error or ("OK" if success else "Connection failed")),
        latency_ms=result.get("latency_ms") or elapsed_ms,
        model=model_name,
        tokens=0,
        error=error,
        provider=provider.value,
        modality=modality,
        duration_seconds=request.duration_seconds,
    )


@router.post(
    "/test-video",
    response_model=MediaSmokeTestResponse,
    summary="Test Video Provider Smoke Endpoint",
    description="Lightweight connectivity and auth smoke test for a video provider or saved config.",
    responses=build_responses(None),
)
async def test_video_smoke(
    request: MediaSmokeTestRequest,
    db: Session = Depends(get_db),
    user_id: str = "sovereign",
):
    return await _run_media_smoke_test(request, "video", db, user_id)


@router.post(
    "/test-audio",
    response_model=MediaSmokeTestResponse,
    summary="Test Audio Provider Smoke Endpoint",
    description="Lightweight connectivity and auth smoke test for an audio provider or saved config.",
    responses=build_responses(None),
)
async def test_audio_smoke(
    request: MediaSmokeTestRequest,
    db: Session = Depends(get_db),
    user_id: str = "sovereign",
):
    return await _run_media_smoke_test(request, "audio", db, user_id)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/unit/test_media_smoke_and_cost.py -v`
Expected: All 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/api/routes/models.py backend/tests/unit/test_media_smoke_and_cost.py
git commit -m "feat(24.1.4): add /models/test-video and /models/test-audio smoke endpoints"
```

---

### Task 3: Per-Second/Minute Media Spend Logging & Atomic `record_spend()` Without Double-Counting

**Files:**
- Modify: `backend/services/api_key_manager.py:495-525`
- Modify: `backend/services/model_provider.py:465-485` and `backend/services/model_provider.py:565-605`
- Test: `backend/tests/unit/test_media_smoke_and_cost.py`

**Interfaces:**
- Consumes: `APIKeyManager.record_spend(key_id, cost_usd, tokens_used=0, db=None)`, `ModelUsageLog`
- Produces:
  - `calculate_media_cost(model_name: str, provider: ProviderType, duration_seconds: float, unit_rate: Optional[float] = None, unit: str = "second") -> tuple[float, float]`
  - `log_media_usage(config: UserModelConfig, *, model_used: str, modality: str, duration_seconds: float, unit_rate: Optional[float] = None, unit: str = "second", latency_ms: int = 0, success: bool = True, error: Optional[str] = None, agentium_id: str = "system", extra_metadata: Optional[Dict[str, Any]] = None, db: Optional[Session] = None) -> Dict[str, Any]`
  - `APIKeyManager.record_spend()` atomically updates `current_spend_usd`, `last_spend_reset`, `total_requests`, `total_tokens`, `estimated_cost_usd`, and `last_used_at` in one SQL `UPDATE`.
  - `BaseModelProvider._log_usage()` no longer calls `self.config.increment_usage(...)` so `ModelService.generate()` / `generate_with_agent_tools()` do not double-count `total_requests` or `estimated_cost_usd`.

- [ ] **Step 1: Write failing tests for media cost calculation, `log_media_usage`, and no double-counting**

Append to `backend/tests/unit/test_media_smoke_and_cost.py`:

```python
from unittest.mock import MagicMock
from backend.models.entities.user_config import ModelUsageLog, UserModelConfig
from backend.services.model_provider import calculate_media_cost, log_media_usage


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest backend/tests/unit/test_media_smoke_and_cost.py -k "media_cost or log_media_usage" -v`
Expected: FAIL (`ImportError: cannot import name 'calculate_media_cost'`).

- [ ] **Step 3: Implement atomic counter update in `api_key_manager.py` and media spend helpers in `model_provider.py`**

In `backend/services/api_key_manager.py`, extend the SQL `UPDATE` inside `record_spend()` to also track `total_tokens` and `last_used_at`:

```python
                    total_requests = COALESCE(total_requests, 0) + 1,
                    total_tokens = COALESCE(total_tokens, 0) + :tokens_used,
                    estimated_cost_usd = COALESCE(estimated_cost_usd, 0) + :cost_usd,
                    last_used_at = :now
                WHERE id = :key_id
                RETURNING current_spend_usd, monthly_budget_usd
            """),
            {"key_id": key_id, "cost_usd": cost_usd, "tokens_used": tokens_used, "now": now},
```

In `backend/services/model_provider.py`, right after `calculate_cost(...)`, add:

```python
_FREE_MEDIA_PROVIDERS = frozenset({
    ProviderType.LOCAL,
    ProviderType.EDGE_TTS,
    ProviderType.KOKORO,
    ProviderType.COMFYUI_LOCAL,
})

# Default fallback USD rates per second when caller omits unit_rate.
MEDIA_UNIT_RATES_PER_SECOND: Dict[ProviderType, float] = {
    ProviderType.LUMA:       0.08,
    ProviderType.RUNWAY:     0.10,
    ProviderType.KLING:      0.07,
    ProviderType.MINIMAX:    0.06,
    ProviderType.REPLICATE:  0.05,
    ProviderType.ELEVENLABS: 0.005,
    ProviderType.OPENAI_TTS: 0.00025,
    ProviderType.MUSICGEN:   0.002,
    ProviderType.SUNO:       0.01,
}


def calculate_media_cost(
    model_name: str,
    provider: ProviderType,
    duration_seconds: float,
    unit_rate: Optional[float] = None,
    unit: str = "second",
) -> tuple[float, float]:
    """Return ``(cost_usd, resolved_unit_rate)`` for time-billed media generation."""
    if provider in _FREE_MEDIA_PROVIDERS or duration_seconds <= 0:
        return 0.0, 0.0

    resolved_rate = (
        float(unit_rate)
        if unit_rate is not None
        else float(MEDIA_UNIT_RATES_PER_SECOND.get(provider, 0.0))
    )
    if unit == "minute":
        cost = (duration_seconds / 60.0) * resolved_rate
    else:
        cost = duration_seconds * resolved_rate
    return round(cost, 8), resolved_rate


def log_media_usage(
    config: UserModelConfig,
    *,
    model_used: str,
    modality: str,
    duration_seconds: float,
    unit_rate: Optional[float] = None,
    unit: str = "second",
    latency_ms: int = 0,
    success: bool = True,
    error: Optional[str] = None,
    agentium_id: str = "system",
    extra_metadata: Optional[Dict[str, Any]] = None,
    db=None,
) -> Dict[str, Any]:
    """Persist a media ``ModelUsageLog`` row and book spend atomically.

    Uses ``APIKeyManager.record_spend()`` instead of ``config.increment_usage()``
    so rolling counters are updated atomically once (no double-counting).
    """
    from backend.services.api_key_manager import api_key_manager

    cost_usd, resolved_rate = calculate_media_cost(
        model_name=model_used,
        provider=config.provider,
        duration_seconds=duration_seconds,
        unit_rate=unit_rate,
        unit=unit,
    )
    metadata: Dict[str, Any] = {
        "agentium_id": agentium_id,
        "modality": modality,
        "duration_seconds": duration_seconds,
        "unit_rate": resolved_rate,
        "unit": unit,
    }
    if extra_metadata:
        metadata.update(extra_metadata)

    def _write(session) -> Dict[str, Any]:
        session.add(ModelUsageLog(
            config_id=config.id,
            provider=config.provider,
            model_used=model_used,
            request_type=modality,
            total_tokens=0,
            prompt_tokens=0,
            completion_tokens=0,
            latency_ms=latency_ms,
            success=success,
            error_message=error,
            cost_usd=cost_usd,
            request_metadata=metadata,
            agentium_id=agentium_id,
        ))
        spend_state = api_key_manager.record_spend(
            config.id, cost_usd, tokens_used=0, db=session
        )
        session.commit()
        return spend_state

    if db is not None:
        spend_state = _write(db)
    else:
        with get_db_context() as session:
            spend_state = _write(session)

    return {
        "cost_usd": cost_usd,
        "unit_rate": resolved_rate,
        "duration_seconds": duration_seconds,
        "spend": spend_state,
    }
```

In `BaseModelProvider._log_usage()` (`backend/services/model_provider.py:570-573`), remove `self.config.increment_usage(total_tokens, cost_usd=cost)` so `ModelService.generate()` / `generate_with_agent_tools()` do not double-count `total_requests` and `estimated_cost_usd` alongside `api_key_manager.record_spend()`.

- [ ] **Step 4: Run all focused unit tests**

Run: `pytest backend/tests/unit/test_media_smoke_and_cost.py backend/tests/unit/test_provider_credential_validation.py backend/tests/unit/test_provider_capabilities.py -v`
Expected: All tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/api_key_manager.py backend/services/model_provider.py backend/tests/unit/test_media_smoke_and_cost.py
git commit -m "feat(24.1.4): add media spend logging with atomic record_spend and prevent double-counting"
```

---

### Task 4: Verification & Update `TODO.md`

**Files:**
- Modify: `docs/documents/TODO.md:1239`

- [ ] **Step 1: Run full relevant test batch**

Run: `pytest backend/tests/unit/test_provider_credential_validation.py backend/tests/unit/test_media_smoke_and_cost.py backend/tests/unit/test_provider_capabilities.py backend/tests/unit/test_models_provider_normalization.py -v`
Expected: All tests PASS.

- [ ] **Step 2: Mark `24.1.4` complete in `docs/documents/TODO.md`**

Change `- [/] **24.1.4**` to `- [x] **24.1.4**` and note the completed commit SHA and test count.

- [ ] **Step 3: Commit**

```bash
git add docs/documents/TODO.md
git commit -m "docs: mark 24.1.4 complete in TODO.md"
```
