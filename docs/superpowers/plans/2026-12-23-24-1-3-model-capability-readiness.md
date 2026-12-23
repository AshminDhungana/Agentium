# 24.1.3 Model Capability Detection, Config Persistence & Readiness Check Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete backend media-provider support: conservative capability flags and curated defaults, `COMFYUI_LOCAL` local-provider behavior, schema/API persistence of `modality` and `extra_params`, provider value normalization for all config request schemas, and the `user_has_video_audio_models(db, user_id)` readiness helper.

**Architecture:** Extend the existing provider registry in `backend/services/model_provider.py` with media-only capability constants, a shared default-model map, `get_default_modality()`, and the readiness query helper. Extend `UserModelConfig` local URL/key handling for `COMFYUI_LOCAL`. Keep schema/persistence changes in `backend/api/routes/models.py`: one shared provider coercer, create/update fields, serialization, and `/models/providers` metadata sourced from the shared registry.

**Tech Stack:** Python 3.x, FastAPI, Pydantic v2, SQLAlchemy, pytest, pytest-asyncio.

## Global Constraints

- Spec: `docs/superpowers/specs/2026-12-23-24-1-3-model-capability-readiness-design.md`
- No frontend changes (`24.1.5`), no credential probe/header fixes (`24.1.4`), no generation adapters or gate wiring (`24.2+`).
- No Alembic migration: `user_model_configs.modality` and `extra_params` already exist.
- Capability flags are boolean flags only (`supports_image`, `supports_native_audio`); do not add `image` or `native_audio` to `PROVIDER_MODALITIES` modality lists.
- Conservative media flag matrix: `supports_image=True` only for `REPLICATE` and `COMFYUI_LOCAL`; `supports_native_audio=True` only for `KLING` and `MINIMAX`; all other media/text providers are `False` for both.
- `COMFYUI_LOCAL` requires no API key and resolves base URL as `local_server_url` → `api_base_url` → `http://localhost:8188`.
- Provider normalization must support lowercase media values (`luma`, `elevenlabs`, `comfyui_local`), uppercase media values (`LUMA`, `ELEVENLABS`, `COMFYUI_LOCAL`), lowercase text values (`openai`), and uppercase text values (`OPENAI`); unknown values must still fail validation with HTTP 422.
- On create, omitted `modality` derives from the provider; explicit unsupported/invalid modality returns 422. On update, invalid/unsupported modality returns HTTP 400 with code `INVALID_MODALITY`; explicit `null` for `modality` or `extra_params` means no change.
- `user_has_video_audio_models(db, user_id)` return shape is exactly `{"video": bool, "audio": bool, "image": bool, "has_any": bool, "missing": [...]}` with `missing` ordered `video`, `audio`, `image`. Only `ConnectionStatus.ACTIVE` configs in scope (`str(user_id)`, `"sovereign"`, `NULL`) count.
- Do not touch the pre-existing deleted `vuln-audit-output/*` files.

---

### Task 1: Capability registry, curated defaults & COMFYUI_LOCAL local behavior

**Files:**
- Modify: `backend/services/model_provider.py:1894-1950` (capability constants), `:1995-2019` (`get_provider_capabilities`), `:2889-2956` (`_get_default_models`)
- Modify: `backend/models/entities/user_config.py:285-298`, `:314-343`
- Test: `backend/tests/unit/test_provider_capabilities.py`

**Interfaces:**
- Produces: module-level `IMAGE_CAPABLE_PROVIDERS: set[ProviderType]`, `NATIVE_AUDIO_PROVIDERS: set[ProviderType]`, `MEDIA_PROVIDER_DEFAULT_MODELS: Dict[ProviderType, List[str]]`, `get_default_modality(provider: ProviderType) -> str`.
- Produces: `get_provider_capabilities(provider)` gains `supports_image: bool`, `supports_native_audio: bool`, and `requires_api_key=False` for `COMFYUI_LOCAL`.
- Produces: `ModelService._get_default_models(provider)` returns curated media lists; `UserModelConfig.requires_api_key()` and `get_effective_base_url()` handle `COMFYUI_LOCAL`.

- [ ] **Step 1: Write the failing tests**

In `backend/tests/unit/test_provider_capabilities.py`, update the imports to include `UserModelConfig`, the new constants/helpers, and `ModelService`:

```python
from backend.models.entities.user_config import ProviderType, UserModelConfig
from backend.services.model_provider import (
    PROVIDER_MODALITIES,
    IMAGE_CAPABLE_PROVIDERS,
    NATIVE_AUDIO_PROVIDERS,
    MEDIA_PROVIDER_DEFAULT_MODELS,
    ModelService,
    get_default_modality,
    get_provider_modalities,
    provider_supports_modality,
    get_providers_by_modality,
    get_all_modalities,
    get_provider_capabilities,
)
```

Add this module-level matrix after the imports (before the classes):

```python
MEDIA_FLAG_MATRIX = {
    ProviderType.LUMA: (False, False),
    ProviderType.RUNWAY: (False, False),
    ProviderType.REPLICATE: (True, False),
    ProviderType.KLING: (False, True),
    ProviderType.MINIMAX: (False, True),
    ProviderType.COMFYUI_LOCAL: (True, False),
    ProviderType.ELEVENLABS: (False, False),
    ProviderType.OPENAI_TTS: (False, False),
    ProviderType.KOKORO: (False, False),
    ProviderType.EDGE_TTS: (False, False),
    ProviderType.MUSICGEN: (False, False),
    ProviderType.SUNO: (False, False),
}
```

Add this class at the end of the file before `if __name__ == "__main__":`:

```python
class TestMediaCapabilitiesAndDefaults:
    """Tests for Section 24.1.3 media flags, defaults and local provider behavior."""

    @pytest.mark.parametrize(
        "provider, expected_image, expected_native_audio",
        [(p, flags[0], flags[1]) for p, flags in MEDIA_FLAG_MATRIX.items()],
    )
    def test_media_provider_capability_flags(self, provider, expected_image, expected_native_audio):
        caps = get_provider_capabilities(provider)
        assert caps["supports_image"] is expected_image
        assert caps["supports_native_audio"] is expected_native_audio

    @pytest.mark.parametrize("provider", [ProviderType.OPENAI, ProviderType.ANTHROPIC, ProviderType.LOCAL])
    def test_text_providers_have_no_extra_media_flags(self, provider):
        caps = get_provider_capabilities(provider)
        assert caps["supports_image"] is False
        assert caps["supports_native_audio"] is False

    def test_comfyui_local_requires_no_api_key(self):
        caps = get_provider_capabilities(ProviderType.COMFYUI_LOCAL)
        assert caps["requires_api_key"] is False
        config = UserModelConfig(provider=ProviderType.COMFYUI_LOCAL)
        assert config.requires_api_key() is False

    def test_comfyui_local_base_url_resolution(self):
        default_cfg = UserModelConfig(provider=ProviderType.COMFYUI_LOCAL)
        assert default_cfg.get_effective_base_url() == "http://localhost:8188"

        api_cfg = UserModelConfig(
            provider=ProviderType.COMFYUI_LOCAL,
            api_base_url="http://api:8188",
        )
        assert api_cfg.get_effective_base_url() == "http://api:8188"

        local_cfg = UserModelConfig(
            provider=ProviderType.COMFYUI_LOCAL,
            local_server_url="http://local:8188",
            api_base_url="http://api:8188",
        )
        assert local_cfg.get_effective_base_url() == "http://local:8188"

    @pytest.mark.parametrize(
        "provider, expected",
        [
            (ProviderType.LUMA, "video"),
            (ProviderType.ELEVENLABS, "audio"),
            (ProviderType.OPENAI, "text"),
            (ProviderType.REPLICATE, "video"),
            (ProviderType.COMFYUI_LOCAL, "video"),
            (ProviderType.OPENAI_TTS, "audio"),
        ],
    )
    def test_get_default_modality(self, provider, expected):
        assert get_default_modality(provider) == expected

    def test_media_default_models_are_curated_lists(self):
        assert set(MEDIA_PROVIDER_DEFAULT_MODELS) == set(MEDIA_FLAG_MATRIX)
        for provider in MEDIA_FLAG_MATRIX:
            models = ModelService._get_default_models(provider)
            assert models == MEDIA_PROVIDER_DEFAULT_MODELS[provider]
            assert len(models) > 0
            assert "model-1" not in models
            assert "model-2" not in models
```

- [ ] **Step 2: Run the tests to verify they fail**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_provider_capabilities.py --no-cov -v
```

Expected: collection/import failure for `IMAGE_CAPABLE_PROVIDERS` / `MEDIA_PROVIDER_DEFAULT_MODELS` (or `KeyError` / missing constants once imports exist).

- [ ] **Step 3: Implement the capability constants and helpers**

In `backend/services/model_provider.py`, immediately after the `PROVIDER_MODALITIES` dictionary (before `get_provider_modalities`), add:

```python
# Providers whose configured models can also produce still/reference images
# (Identity Vault keyframes, image-to-video references).
IMAGE_CAPABLE_PROVIDERS = {
    ProviderType.REPLICATE,
    ProviderType.COMFYUI_LOCAL,
}

# Providers whose generated video clips may ship with a native audio track.
NATIVE_AUDIO_PROVIDERS = {
    ProviderType.KLING,
    ProviderType.MINIMAX,
}

# Curated fallback models for the 12 media providers. Shared with
# GET /api/v1/models/providers so display and fallback lists cannot drift.
MEDIA_PROVIDER_DEFAULT_MODELS: Dict[ProviderType, List[str]] = {
    ProviderType.LUMA: ["ray-2", "ray-1.6", "ray-1.5"],
    ProviderType.RUNWAY: ["gen-3-alpha", "gen-3-alpha-turbo", "gen-2"],
    ProviderType.REPLICATE: ["luma/ray-2", "kwaivgi/kling-v1.6", "minimax/video-01"],
    ProviderType.KLING: ["kling-v1.6", "kling-v1.5", "kling-v1.0"],
    ProviderType.MINIMAX: ["video-01", "video-01-live"],
    ProviderType.COMFYUI_LOCAL: ["wan2.1", "ltx-video", "hunyuan-video", "custom"],
    ProviderType.ELEVENLABS: ["eleven_multilingual_v2", "eleven_turbo_v2", "eleven_flash_v2"],
    ProviderType.OPENAI_TTS: ["tts-1", "tts-1-hd", "gpt-4o-mini-tts"],
    ProviderType.KOKORO: ["kokoro-v0.19", "kokoro-v1.0"],
    ProviderType.EDGE_TTS: ["en-US-AriaNeural", "en-US-GuyNeural", "zh-CN-XiaoxiaoNeural"],
    ProviderType.MUSICGEN: ["musicgen-large", "musicgen-medium", "musicgen-small", "musicgen-melody"],
    ProviderType.SUNO: ["chirp-v3", "chirp-v3.5"],
}
```

Immediately after `get_provider_modalities` (around line 1950), add:

```python
def get_default_modality(provider: ProviderType) -> str:
    """Return the provider's primary modality (first supported, else 'text')."""
    modalities = get_provider_modalities(provider)
    return modalities[0] if modalities else "text"
```

Update `get_provider_capabilities` to return:

```python
    return {
        "modalities": modalities,
        "supports_text": "text" in modalities,
        "supports_video": "video" in modalities,
        "supports_audio": "audio" in modalities,
        "supports_image": provider in IMAGE_CAPABLE_PROVIDERS,
        "supports_native_audio": provider in NATIVE_AUDIO_PROVIDERS,
        "provider_class": provider_class.__name__ if provider_class else "Unknown",
        "requires_api_key": provider not in {
            ProviderType.LOCAL,
            ProviderType.KOKORO,
            ProviderType.EDGE_TTS,
            ProviderType.COMFYUI_LOCAL,
        },
    }
```

Update the end of `ModelService._get_default_models` (replace `return defaults.get(provider, ["model-1", "model-2"])`):

```python
        if provider in defaults:
            return defaults[provider]
        if provider in MEDIA_PROVIDER_DEFAULT_MODELS:
            return list(MEDIA_PROVIDER_DEFAULT_MODELS[provider])
        return ["model-1", "model-2"]
```

- [ ] **Step 4: Implement COMFYUI_LOCAL local-provider behavior**

In `backend/models/entities/user_config.py`, add the default base URL entry after `ProviderType.MINIMAX`:

```python
        ProviderType.COMFYUI_LOCAL: "http://localhost:8188",
```

In `get_effective_base_url`, after the existing `ProviderType.LOCAL` block, add:

```python
        if self.provider == ProviderType.COMFYUI_LOCAL:
            return (
                self.local_server_url
                or self.api_base_url
                or self._DEFAULT_BASE_URLS[ProviderType.COMFYUI_LOCAL]
            )
```

In `requires_api_key`, add `COMFYUI_LOCAL` to the no-key list:

```python
        no_key_required = [
            ProviderType.LOCAL,
            ProviderType.KOKORO,           # Local inference
            ProviderType.EDGE_TTS,         # Free Microsoft service
            ProviderType.COMFYUI_LOCAL,    # Local ComfyUI instance
        ]
```

- [ ] **Step 5: Run the tests to verify they pass**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_provider_capabilities.py --no-cov -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/services/model_provider.py backend/models/entities/user_config.py backend/tests/unit/test_provider_capabilities.py
git commit -m "feat(24.1.3): complete media capability registry and COMFYUI_LOCAL handling"
```

---

### Task 2: Provider API metadata/materialized flags & validation response surface

**Files:**
- Modify: `backend/api/routes/models.py:23-26` (imports), `:143-157` (`ProviderInfo`), `:252-261` (`ProviderValidationResponse`), `:520-664` (`list_providers` metadata/build), `:1030-1072` (`validate_provider_config` route)
- Modify: `backend/services/model_provider.py:3226-3256` (`ModelService.validate_provider_config` both return branches)
- Test: `backend/tests/api/test_models_config.py`, `backend/tests/unit/test_provider_credential_validation.py`

**Interfaces:**
- Consumes: `MEDIA_PROVIDER_DEFAULT_MODELS`, `get_provider_capabilities` from Task 1.
- Produces: `ProviderInfo` and `ProviderValidationResponse` include `supports_image: bool = False` and `supports_native_audio: bool = False`; `/models/providers` reports media `popular_models` from `MEDIA_PROVIDER_DEFAULT_MODELS` and `requires_api_key` from `get_provider_capabilities`; `ModelService.validate_provider_config` returns the two flags in success and failure branches.

- [ ] **Step 1: Write failing API and capability response tests**

In `backend/tests/api/test_models_config.py`, add this test to `TestProvidersList` after `test_local_provider_requires_no_key`:

```python
    @pytest.mark.asyncio
    async def test_media_provider_capability_flags_and_default_models(self, auth_client: AsyncClient):
        resp = await auth_client.get("/api/v1/models/providers")
        assert resp.status_code == 200
        by_id = {p["id"]: p for p in resp.json()}

        media_ids = {
            "luma", "runway", "replicate", "kling", "minimax", "comfyui_local",
            "elevenlabs", "openai_tts", "kokoro", "edge_tts", "musicgen", "suno",
        }
        assert media_ids <= set(by_id)

        image_ids = {"replicate", "comfyui_local"}
        native_audio_ids = {"kling", "minimax"}
        for provider_id in media_ids:
            assert by_id[provider_id]["supports_image"] is (provider_id in image_ids)
            assert by_id[provider_id]["supports_native_audio"] is (provider_id in native_audio_ids)
            assert len(by_id[provider_id]["popular_models"]) > 0

        assert by_id["comfyui_local"]["supports_image"] is True
        assert by_id["kling"]["supports_native_audio"] is True
        assert by_id["comfyui_local"]["requires_api_key"] is False
        assert by_id["luma"]["requires_api_key"] is True
```

Add a new class in `backend/tests/api/test_models_config.py` before `TestEncryption`:

```python
class TestProviderValidationApi:
    """24.1.3 — validate-config forwards media capability flags."""

    @pytest.mark.asyncio
    async def test_validate_config_endpoint_forwards_media_flags(
        self, auth_client: AsyncClient, monkeypatch
    ):
        from backend.services.model_provider import ModelService

        async def fake_validate(
            provider,
            api_key=None,
            base_url=None,
            local_server_url=None,
            default_model=None,
        ):
            return {
                "valid": False,
                "credential_test": {"success": False, "error": "Invalid API key"},
                "models": [],
                "pricing": {},
                "modalities": ["video", "audio"],
                "supports_text": False,
                "supports_video": True,
                "supports_audio": True,
                "supports_image": True,
                "supports_native_audio": False,
            }

        monkeypatch.setattr(
            ModelService, "validate_provider_config", staticmethod(fake_validate)
        )
        resp = await auth_client.post(
            "/api/v1/models/providers/validate-config",
            json={"provider": "replicate"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["modalities"] == ["video", "audio"]
        assert data["supports_image"] is True
        assert data["supports_native_audio"] is False
```

In `backend/tests/unit/test_provider_credential_validation.py`, extend `test_get_provider_capabilities_structure` with:

```python
        assert "supports_image" in caps
        assert "supports_native_audio" in caps
        assert caps["supports_image"] is False
        assert caps["supports_native_audio"] is False
```

Add this async test after `test_validate_provider_config_replicate`:

```python
    @pytest.mark.asyncio
    async def test_validate_provider_config_success_branch_includes_media_flags(self, monkeypatch):
        async def fake_test_credentials(*args, **kwargs):
            return {
                "success": True,
                "message": "ok",
                "latency_ms": 1,
                "model": "kling-v1.6",
                "tokens": 0,
            }

        async def fake_list_models(*args, **kwargs):
            return ["kling-v1.6"]

        async def fake_fetch_pricing(*args, **kwargs):
            return {}

        monkeypatch.setattr(
            ModelService, "test_provider_credentials", staticmethod(fake_test_credentials)
        )
        monkeypatch.setattr(
            ModelService, "list_models_for_provider", staticmethod(fake_list_models)
        )
        monkeypatch.setattr(
            ModelService, "fetch_model_pricing", staticmethod(fake_fetch_pricing)
        )

        result = await ModelService.validate_provider_config(ProviderType.KLING)
        assert result["valid"] is True
        assert result["supports_video"] is True
        assert result["supports_image"] is False
        assert result["supports_native_audio"] is True
```

Also add to the existing `test_validate_provider_config_replicate`:

```python
        assert result["supports_image"] is True
        assert result["supports_native_audio"] is False
```

- [ ] **Step 2: Run the tests to verify they fail**

Run from `backend/`:

```powershell
python -m pytest tests/api/test_models_config.py::TestProvidersList::test_media_provider_capability_flags_and_default_models tests/api/test_models_config.py::TestProviderValidationApi tests/unit/test_provider_credential_validation.py --no-cov -v
```

Expected: missing `supports_image` / `supports_native_audio`, and `comfyui_local` / media metadata assertions fail.

- [ ] **Step 3: Update the provider capability schema and `/models/providers` route**

In `backend/api/routes/models.py`, update the model-provider import:

```python
from backend.services.model_provider import (
    ModelService,
    MEDIA_PROVIDER_DEFAULT_MODELS,
    get_provider_capabilities,
)
```

In `ProviderInfo`, add fields after `supports_audio`:

```python
    supports_image: bool = False
    supports_native_audio: bool = False
```

In `ProviderValidationResponse`, add fields after `supports_audio`:

```python
    supports_image: bool = False
    supports_native_audio: bool = False
```

In `list_providers()` `provider_metadata`, replace the `popular_models` values for the 12 media entries with the shared registry references:

```python
# LUMA entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.LUMA],
# RUNWAY entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.RUNWAY],
# REPLICATE entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.REPLICATE],
# KLING entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.KLING],
# MINIMAX entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.MINIMAX],
# COMFYUI_LOCAL entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.COMFYUI_LOCAL],
# ELEVENLABS entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.ELEVENLABS],
# OPENAI_TTS entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.OPENAI_TTS],
# KOKORO entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.KOKORO],
# EDGE_TTS entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.EDGE_TTS],
# MUSICGEN entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.MUSICGEN],
# SUNO entry
"popular_models": MEDIA_PROVIDER_DEFAULT_MODELS[ProviderType.SUNO],
```

In the `ProviderInfo(...)` construction in `list_providers()`, use capabilities for `requires_api_key` and add the two flags:

```python
        providers.append(ProviderInfo(
            id=provider_type.value,
            name=meta["name"],
            display_name=meta["display_name"],
            requires_api_key=capabilities["requires_api_key"],
            requires_base_url=meta["requires_base_url"],
            default_base_url=meta["default_base_url"],
            description=meta["description"],
            popular_models=meta["popular_models"],
            modalities=capabilities["modalities"],
            supports_text=capabilities["supports_text"],
            supports_video=capabilities["supports_video"],
            supports_audio=capabilities["supports_audio"],
            supports_image=capabilities["supports_image"],
            supports_native_audio=capabilities["supports_native_audio"],
        ))
```

- [ ] **Step 4: Update validation response plumbing**

In `backend/services/model_provider.py` `ModelService.validate_provider_config`, add the two flag keys to both return dictionaries.

Failure branch (after `supports_audio`):

```python
                "supports_image": capabilities["supports_image"],
                "supports_native_audio": capabilities["supports_native_audio"],
```

Success branch (after `supports_audio`):

```python
            "supports_image": capabilities["supports_image"],
            "supports_native_audio": capabilities["supports_native_audio"],
```

In `backend/api/routes/models.py` `validate_provider_config`, add to `ProviderValidationResponse(...)`:

```python
        supports_image=result.get("supports_image", False),
        supports_native_audio=result.get("supports_native_audio", False),
```

- [ ] **Step 5: Run the tests to verify they pass**

Run from `backend/`:

```powershell
python -m pytest tests/api/test_models_config.py::TestProvidersList tests/api/test_models_config.py::TestProviderValidationApi tests/unit/test_provider_credential_validation.py --no-cov -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/api/routes/models.py backend/services/model_provider.py backend/tests/api/test_models_config.py backend/tests/unit/test_provider_credential_validation.py
git commit -m "feat(24.1.3): expose media capability flags on provider APIs"
```

---

### Task 3: Normalize provider enum values across all config request schemas

**Files:**
- Modify: `backend/api/routes/models.py:39-94` (add helper/update `ModelConfigCreate`), `:177-250` (`FetchModelsRequest`, `TestProviderCredentialsRequest`, `ValidateProviderConfigRequest`)
- Test: `backend/tests/unit/test_models_provider_normalization.py` (create), `backend/tests/api/test_models_config.py`

**Interfaces:**
- Consumes: existing `ProviderType` enum values (text providers uppercase, media providers lowercase).
- Produces: shared `_coerce_provider_type(v)` helper; all four config request schemas accept lowercase/uppercase provider values and still reject unknown values with Pydantic `ValidationError` (HTTP 422).

- [ ] **Step 1: Write failing unit and API tests**

Create `backend/tests/unit/test_models_provider_normalization.py`:

```python
"""Provider value normalization for model config API request schemas."""

import pytest
from pydantic import ValidationError

from backend.api.routes.models import (
    FetchModelsRequest,
    ModelConfigCreate,
    TestProviderCredentialsRequest,
    ValidateProviderConfigRequest,
)
from backend.models.entities.user_config import ProviderType


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("luma", ProviderType.LUMA),
        ("LUMA", ProviderType.LUMA),
        ("elevenlabs", ProviderType.ELEVENLABS),
        ("ELEVENLABS", ProviderType.ELEVENLABS),
        ("comfyui_local", ProviderType.COMFYUI_LOCAL),
        ("COMFYUI_LOCAL", ProviderType.COMFYUI_LOCAL),
        ("openai", ProviderType.OPENAI),
        ("OPENAI", ProviderType.OPENAI),
    ],
)
def test_model_config_create_normalizes_provider(raw, expected):
    cfg = ModelConfigCreate(provider=raw, config_name="test", default_model="model")
    assert cfg.provider is expected


@pytest.mark.parametrize(
    "schema",
    [FetchModelsRequest, TestProviderCredentialsRequest, ValidateProviderConfigRequest],
)
@pytest.mark.parametrize(
    "raw, expected",
    [
        ("luma", ProviderType.LUMA),
        ("LUMA", ProviderType.LUMA),
        ("elevenlabs", ProviderType.ELEVENLABS),
        ("ELEVENLABS", ProviderType.ELEVENLABS),
        ("comfyui_local", ProviderType.COMFYUI_LOCAL),
        ("COMFYUI_LOCAL", ProviderType.COMFYUI_LOCAL),
        ("openai", ProviderType.OPENAI),
        ("OPENAI", ProviderType.OPENAI),
    ],
)
def test_other_request_schemas_normalize_provider(schema, raw, expected):
    request = schema(provider=raw)
    assert request.provider is expected


@pytest.mark.parametrize(
    "schema",
    [ModelConfigCreate, FetchModelsRequest, TestProviderCredentialsRequest, ValidateProviderConfigRequest],
)
def test_unknown_provider_still_raises_validation_error(schema):
    kwargs = {"config_name": "test", "default_model": "model"} if schema is ModelConfigCreate else {}
    with pytest.raises(ValidationError):
        schema(provider="bogus-provider", **kwargs)
```

In `backend/tests/api/test_models_config.py`, add `import uuid` at the top and add this method to `TestCreateConfig`:

```python
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "provider, model",
        [
            ("luma", "ray-2"),
            ("elevenlabs", "eleven_multilingual_v2"),
            ("comfyui_local", "wan2.1"),
        ],
    )
    async def test_create_lowercase_media_provider(self, auth_client: AsyncClient, provider, model):
        resp = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": provider,
                "config_name": f"Lower {provider} {uuid.uuid4().hex[:8]}",
                "default_model": model,
            },
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["provider"] == provider
```

- [ ] **Step 2: Run the tests to verify they fail**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_models_provider_normalization.py tests/api/test_models_config.py::TestCreateConfig::test_create_lowercase_media_provider --no-cov -v
```

Expected: failures because lowercase/uppercase media values are rejected with 422 (and uppercase media values fail validation).

- [ ] **Step 3: Implement the shared provider coercer**

In `backend/api/routes/models.py`, after `_validate_effort`, add:

```python
def _coerce_provider_type(v):
    """Accept provider enum values in uppercase, lowercase or mixed case.

    ProviderType has mixed-case values (text providers are uppercase,
    media providers are lowercase). Try the raw value, uppercase, then
    lowercase; return the original value if none match so Pydantic still
    raises a validation error (HTTP 422).
    """
    if isinstance(v, str):
        for candidate in (v, v.upper(), v.lower()):
            try:
                return ProviderType(candidate)
            except ValueError:
                continue
        return v
    return v
```

Replace the four duplicated `_normalize_provider` bodies with the helper call. Each schema keeps its validator hook:

```python
    @field_validator('provider', mode='before')
    @classmethod
    def _normalize_provider(cls, v):
        return _coerce_provider_type(v)
```

Apply this to `ModelConfigCreate`, `FetchModelsRequest`, `TestProviderCredentialsRequest`, and `ValidateProviderConfigRequest`.

- [ ] **Step 4: Run the tests to verify they pass**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_models_provider_normalization.py tests/api/test_models_config.py::TestCreateConfig --no-cov -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git add backend/api/routes/models.py backend/tests/unit/test_models_provider_normalization.py backend/tests/api/test_models_config.py
git commit -m "fix(24.1.3): normalize mixed-case media provider values on request schemas"
```

---

### Task 4: Persist and serialize modality + extra_params on create/update/response

**Files:**
- Modify: `backend/api/routes/models.py`: imports (`model_validator`, `get_default_modality`, `get_provider_modalities`, `provider_supports_modality`), `ModelConfigCreate` (`:52-94`), `ModelConfigUpdate` (`:96-117`), `ModelConfigResponse` (`:119-141`), `_serialize_config` (`:333-375`), `create_config` (`:676-738`), `update_config` (`:841-896`)
- Test: `backend/tests/unit/test_models_config_modality.py` (create), `backend/tests/api/test_models_config.py`

**Interfaces:**
- Consumes: `get_default_modality`, `get_provider_modalities`, `provider_supports_modality` from Task 1; provider normalization from Task 3.
- Produces: `ModelConfigCreate.modality: Optional[str]` (derived when omitted, validated when supplied), `ModelConfigCreate.extra_params: Dict[str, Any]`; `ModelConfigUpdate.modality: Optional[str]`, `ModelConfigUpdate.extra_params: Optional[Dict[str, Any]]`; `ModelConfigResponse.modality: str`, `ModelConfigResponse.extra_params: Dict[str, Any]`; persisted DB columns and update error `INVALID_MODALITY`.

- [ ] **Step 1: Write failing schema/API tests**

Create `backend/tests/unit/test_models_config_modality.py`:

```python
"""Schema tests for modality and extra_params on model config schemas."""

import pytest
from pydantic import ValidationError

from backend.api.routes.models import (
    ModelConfigCreate,
    ModelConfigResponse,
    ModelConfigUpdate,
)


@pytest.mark.parametrize(
    "provider, expected_modality",
    [
        ("luma", "video"),
        ("LUMA", "video"),
        ("elevenlabs", "audio"),
        ("comfyui_local", "video"),
        ("openai", "text"),
        ("replicate", "video"),
    ],
)
def test_create_derives_modality_from_provider(provider, expected_modality):
    cfg = ModelConfigCreate(provider=provider, config_name="test", default_model="model")
    assert cfg.modality == expected_modality
    assert cfg.extra_params == {}


def test_create_normalizes_supported_modality():
    cfg = ModelConfigCreate(
        provider="replicate",
        config_name="test",
        default_model="luma/ray-2",
        modality="AUDIO",
    )
    assert cfg.modality == "audio"


@pytest.mark.parametrize(
    "provider, modality",
    [
        ("luma", "audio"),
        ("openai", "video"),
        ("luma", "image"),
        ("luma", ""),
    ],
)
def test_create_rejects_unsupported_modality(provider, modality):
    with pytest.raises(ValidationError):
        ModelConfigCreate(
            provider=provider,
            config_name="test",
            default_model="model",
            modality=modality,
        )


def test_create_preserves_extra_params():
    params = {"voice_id": "v1", "speed": 1.1}
    cfg = ModelConfigCreate(
        provider="elevenlabs",
        config_name="test",
        default_model="eleven_multilingual_v2",
        extra_params=params,
    )
    assert cfg.extra_params == params


def test_create_rejects_non_dict_extra_params():
    with pytest.raises(ValidationError):
        ModelConfigCreate(
            provider="luma",
            config_name="test",
            default_model="ray-2",
            extra_params=["not", "a", "dict"],
        )


def test_update_accepts_optional_modality_and_extra_params():
    updates = ModelConfigUpdate(modality="video", extra_params={"aspect_ratio": "16:9"})
    assert updates.modality == "video"
    assert updates.extra_params == {"aspect_ratio": "16:9"}
    assert ModelConfigUpdate().modality is None


def test_response_defaults_modality_and_extra_params():
    response = ModelConfigResponse(
        id="cfg-1",
        provider="luma",
        config_name="test",
        default_model="ray-2",
        status="ACTIVE",
        is_default=False,
        requests_per_minute=60,
    )
    assert response.modality == "text"
    assert response.extra_params == {}
```

In `backend/tests/api/test_models_config.py`, update `test_list_response_schema` required set to include `"modality"` and `"extra_params"`:

```python
        required = {
            "id", "provider", "config_name", "default_model", "api_key_masked",
            "status", "is_default", "requests_per_minute", "effort", "settings",
            "last_tested", "total_usage", "modality", "extra_params",
        }
```

Add this class to `backend/tests/api/test_models_config.py` before `TestEncryption`:

```python
class TestMediaConfigFields:
    """24.1.3 — modality and extra_params persistence/serialization."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "provider, expected_provider, model, expected_modality",
        [
            ("luma", "luma", "ray-2", "video"),
            ("elevenlabs", "elevenlabs", "eleven_multilingual_v2", "audio"),
            ("comfyui_local", "comfyui_local", "wan2.1", "video"),
            ("openai", "OPENAI", "gpt-4o", "text"),
            ("replicate", "replicate", "luma/ray-2", "video"),
        ],
    )
    async def test_create_derives_and_persists_modality(
        self,
        auth_client: AsyncClient,
        db_session: Session,
        provider,
        expected_provider,
        model,
        expected_modality,
    ):
        name = f"Derived {provider} {uuid.uuid4().hex[:8]}"
        resp = await auth_client.post(
            "/api/v1/models/configs",
            json={"provider": provider, "config_name": name, "default_model": model},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["provider"] == expected_provider
        assert data["modality"] == expected_modality
        assert data["extra_params"] == {}

        row = db_session.query(UserModelConfig).filter_by(id=data["id"]).first()
        db_session.refresh(row)
        assert row.modality == expected_modality
        assert row.extra_params == {}

    @pytest.mark.asyncio
    async def test_create_persists_and_serializes_extra_params(
        self, auth_client: AsyncClient, db_session: Session
    ):
        params = {"voice_id": "v1", "speed": 1.1}
        resp = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": "elevenlabs",
                "config_name": f"Extra {uuid.uuid4().hex[:8]}",
                "default_model": "eleven_multilingual_v2",
                "modality": "audio",
                "extra_params": params,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["modality"] == "audio"
        assert data["extra_params"] == params

        row = db_session.query(UserModelConfig).filter_by(id=data["id"]).first()
        db_session.refresh(row)
        assert row.modality == "audio"
        assert row.extra_params == params

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "provider, modality",
        [
            ("luma", "audio"),
            ("openai", "video"),
            ("luma", "image"),
        ],
    )
    async def test_create_rejects_unsupported_modality(
        self, auth_client: AsyncClient, provider, modality
    ):
        resp = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": provider,
                "config_name": f"BadMod {uuid.uuid4().hex[:8]}",
                "default_model": "model",
                "modality": modality,
            },
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_create_rejects_non_dict_extra_params(self, auth_client: AsyncClient):
        resp = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": "luma",
                "config_name": f"BadParams {uuid.uuid4().hex[:8]}",
                "default_model": "ray-2",
                "extra_params": "not-a-dict",
            },
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_update_persists_modality_and_extra_params(
        self, auth_client: AsyncClient, db_session: Session
    ):
        create = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": "replicate",
                "config_name": f"UpdateFields {uuid.uuid4().hex[:8]}",
                "default_model": "luma/ray-2",
            },
        )
        assert create.status_code == 200, create.text
        config_id = create.json()["id"]

        resp = await auth_client.put(
            f"/api/v1/models/configs/{config_id}",
            json={"modality": "AUDIO", "extra_params": {"aspect_ratio": "9:16"}},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["modality"] == "audio"
        assert data["extra_params"] == {"aspect_ratio": "9:16"}

        row = db_session.query(UserModelConfig).filter_by(id=config_id).first()
        db_session.refresh(row)
        assert row.modality == "audio"
        assert row.extra_params == {"aspect_ratio": "9:16"}

    @pytest.mark.asyncio
    async def test_update_rejects_unsupported_modality(self, auth_client: AsyncClient):
        create = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": "luma",
                "config_name": f"BadUpdate {uuid.uuid4().hex[:8]}",
                "default_model": "ray-2",
            },
        )
        assert create.status_code == 200, create.text
        config_id = create.json()["id"]

        resp = await auth_client.put(
            f"/api/v1/models/configs/{config_id}",
            json={"modality": "audio"},
        )
        assert resp.status_code == 400
        assert resp.json()["code"] == "INVALID_MODALITY"

    @pytest.mark.asyncio
    async def test_update_explicit_null_leaves_fields_unchanged(self, auth_client: AsyncClient):
        create = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": "elevenlabs",
                "config_name": f"NullUpdate {uuid.uuid4().hex[:8]}",
                "default_model": "eleven_multilingual_v2",
                "modality": "audio",
                "extra_params": {"voice_id": "v1"},
            },
        )
        assert create.status_code == 200, create.text
        config_id = create.json()["id"]

        resp = await auth_client.put(
            f"/api/v1/models/configs/{config_id}",
            json={"modality": None, "extra_params": None},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["modality"] == "audio"
        assert data["extra_params"] == {"voice_id": "v1"}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_models_config_modality.py tests/api/test_models_config.py::TestMediaConfigFields --no-cov -v
```

Expected: schema tests fail because `ModelConfigCreate` has no `modality`/`extra_params` fields; API responses lack the fields and update does not persist them.

- [ ] **Step 3: Implement schema fields and validators**

In `backend/api/routes/models.py` update imports:

```python
from pydantic import BaseModel, SecretStr, Field, field_validator, model_validator
from backend.services.model_provider import (
    ModelService,
    MEDIA_PROVIDER_DEFAULT_MODELS,
    get_default_modality,
    get_provider_capabilities,
    get_provider_modalities,
    provider_supports_modality,
)
```

In `ModelConfigCreate`, add fields after `effort`:

```python
    modality: Optional[str] = None
    extra_params: Dict[str, Any] = Field(default_factory=dict)
```

Add these validators to `ModelConfigCreate` after `_normalize_provider` / before the URL validator (or at the end of the class):

```python
    @field_validator('modality', mode='before')
    @classmethod
    def _normalize_modality(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @model_validator(mode='after')
    def _resolve_modality(self):
        if self.modality is None:
            self.modality = get_default_modality(self.provider)
        elif not provider_supports_modality(self.provider, self.modality):
            supported = ", ".join(get_provider_modalities(self.provider))
            raise ValueError(
                f"Provider {self.provider.value} does not support modality "
                f"'{self.modality}' (supported: {supported})"
            )
        return self
```

In `ModelConfigUpdate`, add optional fields:

```python
    modality: Optional[str] = None
    extra_params: Optional[Dict[str, Any]] = None
```

In `ModelConfigResponse`, add fields after `effort`:

```python
    modality: str = "text"
    extra_params: Dict[str, Any] = Field(default_factory=dict)
```

In `_serialize_config`, add keys alongside `effort`:

```python
        'modality':      config.modality or 'text',
        'extra_params':  config.extra_params or {},
```

In `create_config`, add both fields to the `UserModelConfig(...)` constructor:

```python
        effort            = config.effort,
        modality          = config.modality,
        extra_params      = config.extra_params,
```

- [ ] **Step 4: Implement update semantics**

In `update_config` (`backend/api/routes/models.py`), after the existing `config` lookup/NotFound check and before `if updates.is_default and not config.is_default:`, add:

```python
    normalized_modality = None
    if updates.modality is not None:
        normalized_modality = updates.modality.strip().lower()
        if not provider_supports_modality(config.provider, normalized_modality):
            supported = ", ".join(get_provider_modalities(config.provider))
            raise BadRequestError(
                error=(
                    f"Provider {config.provider.value} does not support modality "
                    f"'{normalized_modality}' (supported: {supported})"
                ),
                code="INVALID_MODALITY",
            )
```

After `update_data = updates.model_dump(exclude_unset=True)`, add:

```python
    update_data.pop("modality", None)
    extra_params = update_data.pop("extra_params", None)
```

After the existing `for field, value in update_data.items():` loop and before the `if "api_key_encrypted" ...` check (or immediately after the loop), add:

```python
    if normalized_modality is not None:
        config.modality = normalized_modality

    if extra_params is not None:
        config.extra_params = extra_params
        flag_modified(config, "extra_params")
```

- [ ] **Step 5: Run the tests to verify they pass**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_models_config_modality.py tests/api/test_models_config.py tests/unit/test_models_schema_effort.py --no-cov -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/api/routes/models.py backend/tests/unit/test_models_config_modality.py backend/tests/api/test_models_config.py
git commit -m "feat(24.1.3): persist and serialize modality and extra_params"
```

---

### Task 5: Add `user_has_video_audio_models(db, user_id)` readiness helper

**Files:**
- Modify: `backend/services/model_provider.py` (imports near top + helper after `get_provider_capabilities`)
- Test: `backend/tests/unit/test_user_model_readiness.py` (create)

**Interfaces:**
- Consumes: `UserModelConfig`, `ProviderType`, `ConnectionStatus`, `get_provider_modalities`, `IMAGE_CAPABLE_PROVIDERS`, and SQLAlchemy `or_`.
- Produces: `user_has_video_audio_models(db, user_id) -> Dict[str, Any]` returning `{"video": bool, "audio": bool, "image": bool, "has_any": bool, "missing": List[str]}`. Scope is ACTIVE configs with `user_id` in `{str(user_id), "sovereign"}` or `user_id IS NULL`.

- [ ] **Step 1: Write the failing readiness tests**

Create `backend/tests/unit/test_user_model_readiness.py`:

```python
"""Unit tests for user_has_video_audio_models (Section 24.1.3)."""

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.models.database import Base
from backend.models.entities.user_config import (
    ConnectionStatus,
    ProviderType,
    UserModelConfig,
)
from backend.services.model_provider import user_has_video_audio_models


@pytest.fixture
def media_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=[UserModelConfig.__table__])
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()


def _add(
    db,
    user_id,
    provider,
    modality="text",
    status=ConnectionStatus.ACTIVE,
):
    cfg = UserModelConfig(
        user_id=user_id,
        provider=provider,
        config_name=f"cfg-{uuid.uuid4().hex[:8]}",
        default_model="test-model",
        modality=modality,
        status=status,
    )
    db.add(cfg)
    db.commit()
    return cfg


def test_empty_scope_returns_all_missing(media_db):
    result = user_has_video_audio_models(media_db, str(uuid.uuid4()))
    assert result == {
        "video": False,
        "audio": False,
        "image": False,
        "has_any": False,
        "missing": ["video", "audio", "image"],
    }


def test_user_uuid_sovereign_and_null_scope(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.LUMA, modality="video")
    _add(media_db, "sovereign", ProviderType.ELEVENLABS, modality="audio")
    _add(media_db, None, ProviderType.COMFYUI_LOCAL, modality="video")

    result = user_has_video_audio_models(media_db, user_id)
    assert result["video"] is True
    assert result["audio"] is True
    assert result["image"] is True
    assert result["has_any"] is True
    assert result["missing"] == []


def test_unrelated_user_config_is_ignored(media_db):
    owner = str(uuid.uuid4())
    _add(media_db, owner, ProviderType.LUMA, modality="video")
    result = user_has_video_audio_models(media_db, str(uuid.uuid4()))
    assert result["has_any"] is False
    assert result["missing"] == ["video", "audio", "image"]


def test_user_id_none_still_checks_sovereign_and_null_scope(media_db):
    _add(media_db, "sovereign", ProviderType.ELEVENLABS, modality="audio")
    _add(media_db, None, ProviderType.LUMA, modality="video")
    result = user_has_video_audio_models(media_db, None)
    assert result["video"] is True
    assert result["audio"] is True
    assert result["image"] is False


@pytest.mark.parametrize(
    "status",
    [ConnectionStatus.TESTING, ConnectionStatus.ERROR, ConnectionStatus.INACTIVE],
)
def test_inactive_configs_are_ignored(media_db, status):
    _add(media_db, str(uuid.uuid4()), ProviderType.LUMA, modality="video", status=status)
    result = user_has_video_audio_models(media_db, str(uuid.uuid4()))
    assert result["has_any"] is False


@pytest.mark.parametrize(
    "provider, expected_modalities",
    [
        (ProviderType.LUMA, {"video"}),
        (ProviderType.ELEVENLABS, {"audio"}),
        (ProviderType.REPLICATE, {"video", "audio"}),
    ],
)
def test_legacy_text_default_falls_back_to_provider_modalities(
    media_db, provider, expected_modalities
):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, provider, modality="text")
    result = user_has_video_audio_models(media_db, user_id)
    actual = {m for m in ("video", "audio") if result[m]}
    assert actual == expected_modalities


def test_openai_text_config_does_not_satisfy_audio(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.OPENAI, modality="text")
    result = user_has_video_audio_models(media_db, user_id)
    assert result["video"] is False
    assert result["audio"] is False
    assert result["image"] is False


def test_replicate_audio_config_satisfies_audio_and_image_only(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.REPLICATE, modality="audio")
    result = user_has_video_audio_models(media_db, user_id)
    assert result["audio"] is True
    assert result["video"] is False
    assert result["image"] is True
    assert result["missing"] == ["video"]


def test_unsupported_non_text_modality_does_not_contribute(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.LUMA, modality="audio")
    result = user_has_video_audio_models(media_db, user_id)
    assert result["has_any"] is False
    assert result["missing"] == ["video", "audio", "image"]


def test_image_flag_from_comfyui_local(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.COMFYUI_LOCAL, modality="video")
    result = user_has_video_audio_models(media_db, user_id)
    assert result["video"] is True
    assert result["image"] is True
```

- [ ] **Step 2: Run the tests to verify they fail**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_user_model_readiness.py --no-cov -v
```

Expected: `ImportError: cannot import name 'user_has_video_audio_models'`.

- [ ] **Step 3: Implement the helper**

In `backend/services/model_provider.py`, add the SQLAlchemy import near the other third-party imports:

```python
from sqlalchemy import or_
```

Immediately after `get_provider_capabilities` (before `build_tool_executor`), add:

```python
def user_has_video_audio_models(db, user_id) -> Dict[str, Any]:
    """Report which media modalities have an ACTIVE in-scope model config.

    Scope covers the caller's user ID, the legacy ``"sovereign"`` owner, and
    ``NULL`` system configs. Only ``ConnectionStatus.ACTIVE`` rows count.
    A legacy row whose stored modality is still the DB default ``"text"`` on
    a provider that does not support text falls back to that provider's
    modalities; otherwise the stored modality is authoritative.
    """
    scope_ids: List[str] = []
    if user_id is not None:
        scope_ids.append(str(user_id))
    if "sovereign" not in scope_ids:
        scope_ids.append("sovereign")

    configs = db.query(UserModelConfig).filter(
        UserModelConfig.status == ConnectionStatus.ACTIVE,
        or_(
            UserModelConfig.user_id.in_(scope_ids),
            UserModelConfig.user_id.is_(None),
        ),
    ).all()

    has_video = False
    has_audio = False
    has_image = False

    for config in configs:
        provider = config.provider
        if not isinstance(provider, ProviderType):
            try:
                provider = ProviderType(provider)
            except (TypeError, ValueError):
                continue

        supported = set(get_provider_modalities(provider))
        stored = (config.modality or "text").strip().lower() or "text"

        if stored in supported:
            effective = {stored}
        elif stored == "text" and "text" not in supported:
            effective = supported
        else:
            effective = set()

        if "video" in effective:
            has_video = True
        if "audio" in effective:
            has_audio = True
        if provider in IMAGE_CAPABLE_PROVIDERS:
            has_image = True

    missing: List[str] = []
    if not has_video:
        missing.append("video")
    if not has_audio:
        missing.append("audio")
    if not has_image:
        missing.append("image")

    return {
        "video": has_video,
        "audio": has_audio,
        "image": has_image,
        "has_any": has_video or has_audio or has_image,
        "missing": missing,
    }
```

- [ ] **Step 4: Run the tests to verify they pass**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_user_model_readiness.py --no-cov -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git add backend/services/model_provider.py backend/tests/unit/test_user_model_readiness.py
git commit -m "feat(24.1.3): add user media model readiness helper"
```

---

### Task 6: Final verification and task bookkeeping

**Files:**
- Modify: `docs/documents/TODO.md:1238`

**Interfaces:**
- Consumes: all implementation and test files from Tasks 1–5.

- [ ] **Step 1: Run the focused regression suite**

Run from `backend/`:

```powershell
python -m pytest tests/unit/test_provider_capabilities.py tests/unit/test_user_model_readiness.py tests/unit/test_models_config_modality.py tests/unit/test_models_provider_normalization.py tests/api/test_models_config.py tests/unit/test_provider_credential_validation.py tests/unit/test_video_provider_enum.py tests/unit/test_audio_provider_enum.py tests/unit/test_models_schema_effort.py tests/unit/models/test_user_audit_models.py --no-cov -v
```

Expected: all focused tests pass. If any existing network-based credential validation test is environment-limited, verify the failures pre-exist on the base commit before treating them as regressions; the new capability/response tests must pass.

- [ ] **Step 2: Update the TODO entry**

Replace line `1238` in `docs/documents/TODO.md` with:

```markdown
  - [x] **24.1.3** `[P0 · S · @backend]` — Model capability detection, config persistence & readiness check: `PROVIDER_MODALITIES`, media capability flags/default models, `COMFYUI_LOCAL` no-key/base-URL handling, provider value normalization, `modality`/`extra_params` persistence & serialization, and `user_has_video_audio_models()` implemented; focused tests pass *(Depends: `5.1`, `5.2` | Blocks: `24.2`)*
```

- [ ] **Step 3: Check the worktree and commit bookkeeping**

Run from the repository root:

```powershell
git status --short
```

Expected: only the TODO update is unstaged after the implementation commits; the pre-existing deleted `vuln-audit-output/*` files remain untouched and are not included.

```powershell
git add docs/documents/TODO.md
git commit -m "docs(24.1.3): mark model capability and readiness task complete"
```
