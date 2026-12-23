# 24.1.3 — Model Capability Detection, Config Persistence & Readiness Check

> **Date**: 2026-12-23
> **Status**: Draft for review
> **Task**: `24.1.3` `[P0 · S · @backend]` — Fix media provider value normalization, persist/serialize `modality` and `extra_params`, complete `COMFYUI_LOCAL` capability/base-URL handling, add `image`/`native_audio` capability flags and default model lists for the 12 media providers, and add `user_has_video_audio_models(db, user_id)`.
> **Depends on**: `5.1`, `5.2` (plus committed `PROVIDER_MODALITIES` work at `2b0327aa`, video/audio schema work at `3e179872`, `5fa442fb`)
> **Blocks**: `24.2` (notably `24.2.2` pre-check gate, `24.5.2` keyframes, `24.9.1` tests)

## Goal

Make media provider configuration first-class end to end in the backend:

1. A lowercase (or uppercase) video/audio provider value is accepted by config schemas instead of failing with 422.
2. A config stores and returns its `modality` and arbitrary provider-specific `extra_params`.
3. `COMFYUI_LOCAL` behaves like a local provider (no API key required, local URL/default URL resolution).
4. Capability responses expose conservative `supports_image` / `supports_native_audio` flags, and every media provider has curated default models.
5. Downstream media gates can call one helper, `user_has_video_audio_models(db, user_id)`, to learn which modalities are available across user, `"sovereign"`, and `NULL` system configs.

## Non-goals

- No frontend types, form fields, or Models page updates (owned by `24.1.5`).
- No credential-probe/header fixes, smoke endpoints, or cost-tracking changes (owned by `24.1.4`).
- No actual generation adapters, Celery work, or pre-check gate wiring (`24.2` onward).
- No Alembic migration: `user_model_configs.modality` (migration `048`) and `extra_params` already exist.
- No change to provider network probes, pricing behavior, or model-listing network logic beyond the curated fallback/default list.

## Design

### 1. Provider value normalization (`backend/api/routes/models.py`)

Replace the four duplicated `_normalize_provider` validators with one module-level helper:

```python
def _coerce_provider_type(v):
    if isinstance(v, str):
        for candidate in (v, v.upper(), v.lower()):
            try:
                return ProviderType(candidate)
            except ValueError:
                continue
        return v
    return v
```

Use it in:

- `ModelConfigCreate.provider` — fixes the 422 on `"luma"`, `"elevenlabs"`, `"comfyui_local"`, etc.
- `FetchModelsRequest.provider`
- `TestProviderCredentialsRequest.provider`
- `ValidateProviderConfigRequest.provider`

Behavior:

- Exact enum value works (`"OPENAI"`, `"luma"`).
- Text providers accept lowercase input (`"openai"` → `ProviderType.OPENAI`).
- Media providers accept uppercase input too (`"LUMA"` → `ProviderType.LUMA`).
- Unknown values are returned unchanged so Pydantic still raises `ValidationError` (HTTP 422).
- Non-string inputs pass through unchanged to Pydantic.

### 2. Capability registry extensions (`backend/services/model_provider.py`)

#### New constants

- `IMAGE_CAPABLE_PROVIDERS = {ProviderType.REPLICATE, ProviderType.COMFYUI_LOCAL}`
- `NATIVE_AUDIO_PROVIDERS = {ProviderType.KLING, ProviderType.MINIMAX}`
- All other 10 media providers and all text providers report both flags as `False`. These are capability flags, not modalities, so existing `modalities` lists and tests remain limited to `text`/`video`/`audio`.

#### `MEDIA_PROVIDER_DEFAULT_MODELS`

Add one module-level mapping for the 12 media providers, mirroring the curated `popular_models` currently listed in `list_providers()`:

| Provider | Default models |
|---|---|
| `LUMA` | `["ray-2", "ray-1.6", "ray-1.5"]` |
| `RUNWAY` | `["gen-3-alpha", "gen-3-alpha-turbo", "gen-2"]` |
| `REPLICATE` | `["luma/ray-2", "kwaivgi/kling-v1.6", "minimax/video-01"]` |
| `KLING` | `["kling-v1.6", "kling-v1.5", "kling-v1.0"]` |
| `MINIMAX` | `["video-01", "video-01-live"]` |
| `COMFYUI_LOCAL` | `["wan2.1", "ltx-video", "hunyuan-video", "custom"]` |
| `ELEVENLABS` | `["eleven_multilingual_v2", "eleven_turbo_v2", "eleven_flash_v2"]` |
| `OPENAI_TTS` | `["tts-1", "tts-1-hd", "gpt-4o-mini-tts"]` |
| `KOKORO` | `["kokoro-v0.19", "kokoro-v1.0"]` |
| `EDGE_TTS` | `["en-US-AriaNeural", "en-US-GuyNeural", "zh-CN-XiaoxiaoNeural"]` |
| `MUSICGEN` | `["musicgen-large", "musicgen-medium", "musicgen-small", "musicgen-melody"]` |
| `SUNO` | `["chirp-v3", "chirp-v3.5"]` |

- `ModelService._get_default_models(provider)` keeps its existing text-provider table and reads `MEDIA_PROVIDER_DEFAULT_MODELS` for the 12 media providers. Unknown providers keep the existing `["model-1", "model-2"]` fallback.
- `list_providers()` in `backend/api/routes/models.py` uses `MEDIA_PROVIDER_DEFAULT_MODELS` for the 12 media metadata entries instead of duplicating the lists, so `/models/providers` and fallback model lists cannot drift.

#### Helpers and capability dictionary

- Add `get_default_modality(provider: ProviderType) -> str`: returns the first entry of `get_provider_modalities(provider)`, falling back to `"text"`. Examples: Luma → `video`, ElevenLabs → `audio`, OpenAI → `text`, Replicate → `video`, ComfyUI Local → `video`.
- Extend `get_provider_capabilities(provider)` with:
  - `supports_image`: `provider in IMAGE_CAPABLE_PROVIDERS`
  - `supports_native_audio`: `provider in NATIVE_AUDIO_PROVIDERS`
  - `requires_api_key`: `False` for `{LOCAL, KOKORO, EDGE_TTS, COMFYUI_LOCAL}`; `True` otherwise.

### 3. `COMFYUI_LOCAL` local-provider behavior (`backend/models/entities/user_config.py`)

- Add `ProviderType.COMFYUI_LOCAL: "http://localhost:8188"` to `UserModelConfig._DEFAULT_BASE_URLS`.
- Add `ProviderType.COMFYUI_LOCAL` to the no-key list in `UserModelConfig.requires_api_key()`.
- In `get_effective_base_url()`, treat `COMFYUI_LOCAL` like `LOCAL` for local URL precedence:
  1. `local_server_url`
  2. `api_base_url`
  3. `http://localhost:8188` (from `_DEFAULT_BASE_URLS`)
- Leave existing `LOCAL` behavior (`local_server_url` → `api_base_url` → `settings.OLLAMA_BASE_URL`) unchanged.

### 4. Config schema, persistence & serialization (`backend/api/routes/models.py`)

#### `ModelConfigCreate`

- Add `modality: Optional[str] = None`.
  - Normalize supplied strings with strip + lowercase.
  - If omitted/`None`, resolve to `get_default_modality(provider)` via an after-model validator.
  - If supplied, reject with `ValidationError` (HTTP 422) when not in the provider's supported modalities.
- Add `extra_params: Dict[str, Any] = Field(default_factory=dict)`. Non-object values fail Pydantic validation with HTTP 422.

#### Persistence

- `create_config()` writes `modality=config.modality` and `extra_params=config.extra_params` on the new `UserModelConfig`.
- Existing universal-config creation keeps the column defaults (`modality="text"`, `extra_params={}`).

#### Serialization

- `_serialize_config()` adds:
  - `"modality": config.modality or "text"`
  - `"extra_params": config.extra_params or {}`
- `ModelConfigResponse` adds `modality: str = "text"` and `extra_params: Dict[str, Any] = Field(default_factory=dict)`.
- List/get/create/update responses all return both fields via `_serialize_config`.

#### `ModelConfigUpdate`

Add optional fields so `24.1.5` can wire the form without another schema change:

- `modality: Optional[str] = None`
- `extra_params: Optional[Dict[str, Any]] = None`

Route semantics in `update_config()`:

- Explicit `null` for either field means "no change" (do not overwrite).
- `modality`: strip + lowercase; validate against the saved config's provider modalities. Invalid/unsupported value raises `BadRequestError` with HTTP 400 and code `INVALID_MODALITY`.
- `extra_params`: replace the stored dict wholesale (no deep merge), then `flag_modified(config, "extra_params")`.
- Keep all existing update behavior (URL validation, API key handling, effort validation, snapshot versioning).

### 5. Provider API surface (`backend/api/routes/models.py`, `backend/services/model_provider.py`)

- `ProviderInfo` adds:
  - `supports_image: bool = False`
  - `supports_native_audio: bool = False`
- `/models/providers`:
  - Populates the two flags from `get_provider_capabilities(provider_type)`.
  - Sources `requires_api_key` from `capabilities["requires_api_key"]` so `COMFYUI_LOCAL` reports `False`.
  - Uses shared default model lists as described in section 2.
- `ProviderValidationResponse` adds the same two flags.
- `ModelService.validate_provider_config()` includes `supports_image` and `supports_native_audio` in both the failure and success return branches.
- The `/models/providers/validate-config` route forwards both fields into `ProviderValidationResponse`.
- Existing `modalities`, `supports_text`, `supports_video`, `supports_audio` values and shapes are unchanged.

### 6. Readiness helper (`backend/services/model_provider.py`)

Add a module-level synchronous function:

```python
def user_has_video_audio_models(db, user_id) -> Dict[str, Any]:
    ...
```

#### Scope query

Query `UserModelConfig` rows where:

- `status == ConnectionStatus.ACTIVE`, and
- `user_id` matches the caller or system/sovereign scope:
  - include `str(user_id)` when `user_id is not None`
  - include `"sovereign"`
  - include `user_id IS NULL` (system configs)

Deduplicate scope IDs; if `user_id is None`, still include `"sovereign"` and `NULL`. Non-active statuses (`TESTING`, `ERROR`, `INACTIVE`) are ignored.

#### Matching rules

For each in-scope active config:

- Resolve provider modalities via `get_provider_modalities(config.provider)`.
- Normalize stored modality to lowercase stripped string; treat empty as `"text"`.
- Effective modality set:
  - If stored modality is supported by the provider → only that modality counts (so a `text` config on multi-modal OpenAI does **not** satisfy audio).
  - Else if stored modality is the legacy/default `"text"` and the provider does not support `"text"` (e.g. pre-24.1.3 Luma, ElevenLabs, Replicate rows persisted with DB default `"text"`) → the provider's supported modalities count (legacy fallback).
  - Else → no modality contribution (unsupported/corrupt value).
- `image` is `True` when any in-scope active config's provider is in `IMAGE_CAPABLE_PROVIDERS` (`REPLICATE` or `COMFYUI_LOCAL`), independent of the stored modality.

#### Return contract

```python
{
    "video": bool,
    "audio": bool,
    "image": bool,
    "has_any": bool,          # video or audio or image
    "missing": List[str],     # subset of ["video", "audio", "image"], fixed order
}
```

- No matching configs → all booleans `False`, `missing == ["video", "audio", "image"]`.
- `missing` follows fixed order `video`, `audio`, `image`, enabling `24.2.2` to pass structured missing-modality metadata directly while treating `image` as optional.
- The helper performs no mutation and does not raise for an empty result.

## Error handling summary

| Condition | Result |
|---|---|
| Unknown provider on create/fetch/test/validate schema | HTTP 422 (Pydantic) |
| Lowercase or uppercase media provider on create/fetch/test/validate | Accepted and normalized |
| Explicit unsupported/invalid modality on create | HTTP 422 (Pydantic) |
| Explicit unsupported/invalid modality on update | HTTP 400, code `INVALID_MODALITY` |
| `extra_params` not a JSON object | HTTP 422 (Pydantic) |
| `modality`/`extra_params` explicit `null` on update | No change |
| Legacy active media row with `modality="text"` | Provider modalities used as fallback in readiness |
| Active config with modality unsupported by provider (non-legacy) | No readiness contribution |
| Inactive configs | Ignored by readiness |
| No configs in scope | All flags false; `missing=["video","audio","image"]` |

## Files affected

- `backend/services/model_provider.py` — `IMAGE_CAPABLE_PROVIDERS`, `NATIVE_AUDIO_PROVIDERS`, `MEDIA_PROVIDER_DEFAULT_MODELS`, `get_default_modality`, capability flags/`requires_api_key`, `_get_default_models` media defaults, `validate_provider_config` flags, `user_has_video_audio_models`.
- `backend/models/entities/user_config.py` — `COMFYUI_LOCAL` default base URL, local URL precedence, `requires_api_key()` no-key handling.
- `backend/api/routes/models.py` — shared provider coercion helper, schema fields/validators, create/update persistence, `_serialize_config`, provider metadata default lists and flags, `requires_api_key` from capabilities, validation response flags.
- Tests:
  - `backend/tests/unit/test_provider_capabilities.py` (extend)
  - `backend/tests/unit/test_user_model_readiness.py` (create)
  - `backend/tests/api/test_models_config.py` (extend)
  - `backend/tests/unit/test_provider_credential_validation.py` (extend structure/response assertions)

## Testing strategy

1. **Capabilities (`test_provider_capabilities.py`)**
   - Full `supports_image` / `supports_native_audio` matrix for all 12 media providers, and `False` for representative text providers.
   - `COMFYUI_LOCAL` `requires_api_key` is `False` in both `get_provider_capabilities()` and `UserModelConfig.requires_api_key()`; `LOCAL`, `KOKORO`, `EDGE_TTS` remain `False`; API-key providers remain `True`.
   - `get_default_modality` for Luma (`video`), ElevenLabs (`audio`), OpenAI (`text`), Replicate (`video`), ComfyUI Local (`video`), OpenAI TTS (`audio`).
   - `_get_default_models` returns non-empty curated lists for all 12 media providers, none containing `"model-1"`, matching `MEDIA_PROVIDER_DEFAULT_MODELS`.
   - `COMFYUI_LOCAL` effective base URL prefers `local_server_url`, then `api_base_url`, then default `http://localhost:8188`.
2. **Readiness (`test_user_model_readiness.py`)**
   - Empty DB → all false, `missing=["video","audio","image"]`, `has_any=False`.
   - User UUID config counts; `"sovereign"` config counts for a UUID caller; `NULL` system config counts; unrelated user UUID config does not count.
   - Inactive configs (`TESTING`, `ERROR`, `INACTIVE`) ignored.
   - Legacy media row with stored `"text"` contributes provider modalities (Luma → video; ElevenLabs → audio; Replicate → video + audio).
   - Explicit modality isolation: OpenAI stored `"audio"` counts audio only, stored `"text"` counts text only; Replicate stored `"audio"` counts audio only yet still marks `image=True` because its provider is image-capable.
   - `image=True` from Replicate or ComfyUI Local active configs; text/video-only non-image providers keep `image=False`.
   - Use a fresh unique UUID per test and `db_session.add(...)` + `flush()` (no commit) so rows roll back cleanly and do not leak across tests.
3. **API/config (`test_models_config.py`)**
   - Create with lowercase media providers (`luma`, `elevenlabs`, `comfyui_local`) → 200; `provider` response matches enum value and derived `modality` is correct.
   - Create with uppercase media provider (`LUMA`) → 200.
   - `extra_params` round-trips in response and DB; default `{}` when omitted.
   - Explicit supported modality accepted; unsupported/invalid modality → 422; non-dict `extra_params` → 422.
   - `PUT /configs/{id}` updates `modality` and `extra_params` in DB and response; invalid modality → 400 `INVALID_MODALITY`; explicit null leaves stored values unchanged.
   - `GET /models/providers` includes `supports_image`/`supports_native_audio` and `COMFYUI_LOCAL` has `requires_api_key == False`; `GET`/`POST`/`PUT` config responses include `modality` and `extra_params`.
   - Shared normalization also works for `FetchModelsRequest`, `TestProviderCredentialsRequest`, and `ValidateProviderConfigRequest` (lowercase/uppercase media providers and invalid values).
4. **Validation response (`test_provider_credential_validation.py`, `test_models_config.py`)**
   - `validate_provider_config()` failure and success branches include `supports_image` / `supports_native_audio`; `/providers/validate-config` response model preserves them (unit test can monkeypatch `ModelService.validate_provider_config` to avoid network).
5. **Regression suite run**
   - `backend/tests/unit/test_provider_capabilities.py`
   - `backend/tests/unit/test_user_model_readiness.py`
   - `backend/tests/api/test_models_config.py`
   - `backend/tests/unit/test_provider_credential_validation.py`
   - `backend/tests/unit/test_video_provider_enum.py`
   - `backend/tests/unit/test_audio_provider_enum.py`
   - `backend/tests/unit/test_models_schema_effort.py`
   - `backend/tests/unit/models/test_user_audit_models.py`
