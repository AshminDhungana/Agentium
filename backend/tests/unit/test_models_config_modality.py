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
