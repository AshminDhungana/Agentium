"""Tests for Audio Provider Enum (Section 24.1.2)."""
import pytest
from backend.models.entities.user_config import ProviderType


class TestAudioProviderEnum:
    """Test that all 6 audio providers exist in ProviderType enum."""

    def test_audio_providers_exist_in_enum(self):
        """All 6 audio providers should be present in ProviderType."""
        audio_providers = [
            "ELEVENLABS",
            "OPENAI_TTS",
            "KOKORO",
            "EDGE_TTS",
            "MUSICGEN",
            "SUNO",
        ]
        for provider_name in audio_providers:
            assert hasattr(ProviderType, provider_name), f"Missing {provider_name} in ProviderType"
            provider_value = getattr(ProviderType, provider_name).value
            assert provider_value, f"Empty value for {provider_name}"
            # Values should be lowercase with underscores
            assert provider_value.islower() or '_' in provider_value

    def test_audio_providers_map_to_openai_compatible(self):
        """Audio providers should map to OpenAICompatibleProvider (except KOKORO which uses LocalProvider)."""
        from backend.services.model_provider import PROVIDERS, OpenAICompatibleProvider, LocalProvider

        # Most audio providers use OpenAICompatibleProvider
        openai_compatible = [
            ProviderType.ELEVENLABS,
            ProviderType.OPENAI_TTS,
            ProviderType.EDGE_TTS,
            ProviderType.MUSICGEN,
            ProviderType.SUNO,
        ]
        for p in openai_compatible:
            assert p in PROVIDERS, f"{p} not in PROVIDERS factory"
            assert PROVIDERS[p] is OpenAICompatibleProvider, f"{p} should use OpenAICompatibleProvider"

        # KOKORO uses LocalProvider for local inference
        assert ProviderType.KOKORO in PROVIDERS, "KOKORO not in PROVIDERS factory"
        assert PROVIDERS[ProviderType.KOKORO] is LocalProvider, "KOKORO should use LocalProvider"

    def test_audio_providers_have_base_urls(self):
        """Audio providers should have default base URLs configured."""
        from backend.models.entities.user_config import UserModelConfig

        config = UserModelConfig()
        audio_providers = [
            ProviderType.ELEVENLABS,
            ProviderType.OPENAI_TTS,
            ProviderType.EDGE_TTS,
            ProviderType.MUSICGEN,
            ProviderType.SUNO,
        ]
        for provider in audio_providers:
            config.provider = provider
            base_url = config.get_effective_base_url()
            assert base_url, f"{provider} should have a default base URL"
            assert base_url.startswith("http"), f"{provider} base URL should be valid: {base_url}"

    def test_kokoro_edge_tts_no_api_key_required(self):
        """KOKORO and EDGE_TTS should not require API keys."""
        from backend.models.entities.user_config import UserModelConfig

        config = UserModelConfig()

        # KOKORO - local inference
        config.provider = ProviderType.KOKORO
        assert not config.requires_api_key(), "KOKORO should not require API key"

        # EDGE_TTS - free Microsoft service
        config.provider = ProviderType.EDGE_TTS
        assert not config.requires_api_key(), "EDGE_TTS should not require API key"

        # Other audio providers should require API keys
        for provider in [
            ProviderType.ELEVENLABS,
            ProviderType.OPENAI_TTS,
            ProviderType.MUSICGEN,
            ProviderType.SUNO,
        ]:
            config.provider = provider
            assert config.requires_api_key(), f"{provider} should require API key"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])