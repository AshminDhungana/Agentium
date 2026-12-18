# backend/tests/unit/test_video_provider_enum.py
import pytest
from backend.models.entities.user_config import ProviderType

def test_video_providers_exist_in_enum():
    """Verify all 6 video generation providers are in ProviderType enum."""
    video_providers = [
        'LUMA', 'RUNWAY', 'REPLICATE', 'KLING', 'MINIMAX', 'COMFYUI_LOCAL'
    ]
    for provider in video_providers:
        assert hasattr(ProviderType, provider), f"Missing {provider} in ProviderType"
        assert getattr(ProviderType, provider).value == provider.lower()

def test_video_providers_map_to_openai_compatible():
    """Verify video providers use OpenAICompatibleProvider in factory."""
    from backend.services.model_provider import PROVIDERS
    video_providers = [
        ProviderType.LUMA, ProviderType.RUNWAY, ProviderType.REPLICATE,
        ProviderType.KLING, ProviderType.MINIMAX, ProviderType.COMFYUI_LOCAL
    ]
    from backend.services.model_provider import OpenAICompatibleProvider
    for provider in video_providers:
        assert PROVIDERS[provider] == OpenAICompatibleProvider, \
            f"{provider} should map to OpenAICompatibleProvider"