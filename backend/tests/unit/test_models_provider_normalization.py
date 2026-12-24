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
