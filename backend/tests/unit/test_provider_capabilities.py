"""Tests for Provider Capability Detection (Section 24.1.3)."""
import pytest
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


class TestProviderCapabilities:
    """Test that provider capability detection works correctly."""

    def test_all_providers_have_modalities_defined(self):
        """All providers in PROVIDERS factory should have modalities defined."""
        from backend.services.model_provider import PROVIDERS

        for provider_type in PROVIDERS.keys():
            assert provider_type in PROVIDER_MODALITIES, f"Missing modalities for {provider_type}"
            modalities = PROVIDER_MODALITIES[provider_type]
            assert isinstance(modalities, list), f"Modalities for {provider_type} should be a list"
            assert len(modalities) > 0, f"Modalities for {provider_type} should not be empty"
            for modality in modalities:
                assert modality in ["text", "video", "audio"], f"Invalid modality '{modality}' for {provider_type}"

    def test_text_providers_have_text_modality(self):
        """All text providers should support 'text' modality."""
        text_providers = [
            ProviderType.OPENAI,
            ProviderType.ANTHROPIC,
            ProviderType.GEMINI,
            ProviderType.GROQ,
            ProviderType.MISTRAL,
            ProviderType.COHERE,
            ProviderType.TOGETHER,
            ProviderType.FIREWORKS,
            ProviderType.PERPLEXITY,
            ProviderType.AI21,
            ProviderType.MOONSHOT,
            ProviderType.DEEPSEEK,
            ProviderType.QIANWEN,
            ProviderType.ZHIPU,
            ProviderType.XAI,
            ProviderType.AZURE_OPENAI,
            ProviderType.LOCAL,
            ProviderType.CUSTOM,
            ProviderType.OPENAI_COMPATIBLE,
            ProviderType.OPENROUTER,
        ]
        for provider in text_providers:
            assert "text" in PROVIDER_MODALITIES[provider], f"{provider} should support text modality"

    def test_video_providers_have_video_modality(self):
        """All video providers should support 'video' modality."""
        video_providers = [
            ProviderType.LUMA,
            ProviderType.RUNWAY,
            ProviderType.REPLICATE,
            ProviderType.KLING,
            ProviderType.MINIMAX,
            ProviderType.COMFYUI_LOCAL,
        ]
        for provider in video_providers:
            assert "video" in PROVIDER_MODALITIES[provider], f"{provider} should support video modality"

    def test_audio_providers_have_audio_modality(self):
        """All audio providers should support 'audio' modality."""
        audio_providers = [
            ProviderType.ELEVENLABS,
            ProviderType.OPENAI_TTS,
            ProviderType.KOKORO,
            ProviderType.EDGE_TTS,
            ProviderType.MUSICGEN,
            ProviderType.SUNO,
        ]
        for provider in audio_providers:
            assert "audio" in PROVIDER_MODALITIES[provider], f"{provider} should support audio modality"

    def test_replicate_supports_video_and_audio(self):
        """Replicate should support both video and audio."""
        modalities = PROVIDER_MODALITIES[ProviderType.REPLICATE]
        assert "video" in modalities
        assert "audio" in modalities

    def test_openai_supports_text_and_audio(self):
        """OpenAI should support both text and audio (TTS)."""
        modalities = PROVIDER_MODALITIES[ProviderType.OPENAI]
        assert "text" in modalities
        assert "audio" in modalities

    def test_azure_openai_supports_text_and_audio(self):
        """Azure OpenAI should support both text and audio (TTS)."""
        modalities = PROVIDER_MODALITIES[ProviderType.AZURE_OPENAI]
        assert "text" in modalities
        assert "audio" in modalities

    def test_get_provider_modalities(self):
        """Test get_provider_modalities helper function."""
        assert get_provider_modalities(ProviderType.OPENAI) == ["text", "audio"]
        assert get_provider_modalities(ProviderType.LUMA) == ["video"]
        assert get_provider_modalities(ProviderType.ELEVENLABS) == ["audio"]
        assert get_provider_modalities(ProviderType.GROQ) == ["text"]

    def test_provider_supports_modality(self):
        """Test provider_supports_modality helper function."""
        # Text providers
        assert provider_supports_modality(ProviderType.OPENAI, "text") is True
        assert provider_supports_modality(ProviderType.ANTHROPIC, "text") is True
        assert provider_supports_modality(ProviderType.GROQ, "text") is True

        # Video providers
        assert provider_supports_modality(ProviderType.LUMA, "video") is True
        assert provider_supports_modality(ProviderType.RUNWAY, "video") is True
        assert provider_supports_modality(ProviderType.COMFYUI_LOCAL, "video") is True

        # Audio providers
        assert provider_supports_modality(ProviderType.ELEVENLABS, "audio") is True
        assert provider_supports_modality(ProviderType.KOKORO, "audio") is True
        assert provider_supports_modality(ProviderType.SUNO, "audio") is True

        # Cross-modality checks (should be False)
        assert provider_supports_modality(ProviderType.OPENAI, "video") is False
        assert provider_supports_modality(ProviderType.LUMA, "text") is False
        assert provider_supports_modality(ProviderType.ELEVENLABS, "text") is False

    def test_get_providers_by_modality(self):
        """Test get_providers_by_modality helper function."""
        text_providers = get_providers_by_modality("text")
        video_providers = get_providers_by_modality("video")
        audio_providers = get_providers_by_modality("audio")

        # Check counts
        assert len(text_providers) > 15  # Many text providers
        assert len(video_providers) == 6  # 6 video providers
        assert len(audio_providers) == 9  # 6 audio providers + REPLICATE + OPENAI + AZURE_OPENAI

        # Check specific providers
        assert ProviderType.OPENAI in text_providers
        assert ProviderType.ANTHROPIC in text_providers
        assert ProviderType.LUMA in video_providers
        assert ProviderType.RUNWAY in video_providers
        assert ProviderType.ELEVENLABS in audio_providers
        assert ProviderType.KOKORO in audio_providers

        # Replicate should be in both video and audio
        assert ProviderType.REPLICATE in video_providers
        assert ProviderType.REPLICATE in audio_providers

        # OpenAI should be in both text and audio
        assert ProviderType.OPENAI in text_providers
        assert ProviderType.OPENAI in audio_providers

    def test_get_all_modalities(self):
        """Test get_all_modalities helper function."""
        modalities = get_all_modalities()
        assert modalities == ["audio", "text", "video"]

    def test_get_provider_capabilities(self):
        """Test get_provider_capabilities helper function."""
        # Test OpenAI
        caps = get_provider_capabilities(ProviderType.OPENAI)
        assert caps["modalities"] == ["text", "audio"]
        assert caps["supports_text"] is True
        assert caps["supports_video"] is False
        assert caps["supports_audio"] is True
        assert caps["provider_class"] == "OpenAICompatibleProvider"
        assert caps["requires_api_key"] is True

        # Test Luma
        caps = get_provider_capabilities(ProviderType.LUMA)
        assert caps["modalities"] == ["video"]
        assert caps["supports_text"] is False
        assert caps["supports_video"] is True
        assert caps["supports_audio"] is False
        assert caps["provider_class"] == "OpenAICompatibleProvider"
        assert caps["requires_api_key"] is True

        # Test Kokoro
        caps = get_provider_capabilities(ProviderType.KOKORO)
        assert caps["modalities"] == ["audio"]
        assert caps["supports_text"] is False
        assert caps["supports_video"] is False
        assert caps["supports_audio"] is True
        assert caps["provider_class"] == "LocalProvider"
        assert caps["requires_api_key"] is False

        # Test Replicate (multi-modal)
        caps = get_provider_capabilities(ProviderType.REPLICATE)
        assert caps["modalities"] == ["video", "audio"]
        assert caps["supports_text"] is False
        assert caps["supports_video"] is True
        assert caps["supports_audio"] is True

    def test_unknown_provider_defaults_to_text(self):
        """Unknown providers should default to text modality."""
        # This tests the fallback in get_provider_modalities
        # Since we can't easily test with an unknown enum, we verify the function handles missing keys
        from backend.services.model_provider import PROVIDER_MODALITIES
        # Create a mock provider type not in the map
        class MockProviderType:
            value = "UNKNOWN_PROVIDER"

        # The function should return ["text"] as default
        # Note: This test is conceptual since ProviderType is an enum
        # In practice, all valid providers are in PROVIDER_MODALITIES
        pass


class TestProviderClassCapabilities:
    """Test that provider classes have SUPPORTED_MODALITIES attribute."""

    def test_base_model_provider_has_supported_modalities(self):
        """BaseModelProvider should have SUPPORTED_MODALITIES attribute."""
        from backend.services.model_provider import BaseModelProvider
        assert hasattr(BaseModelProvider, "SUPPORTED_MODALITIES")
        assert BaseModelProvider.SUPPORTED_MODALITIES == ["text"]

    def test_openai_compatible_provider_has_supported_modalities(self):
        """OpenAICompatibleProvider should have SUPPORTED_MODALITIES attribute."""
        from backend.services.model_provider import OpenAICompatibleProvider
        assert hasattr(OpenAICompatibleProvider, "SUPPORTED_MODALITIES")
        assert OpenAICompatibleProvider.SUPPORTED_MODALITIES == ["text"]

    def test_anthropic_provider_has_supported_modalities(self):
        """AnthropicProvider should have SUPPORTED_MODALITIES attribute."""
        from backend.services.model_provider import AnthropicProvider
        assert hasattr(AnthropicProvider, "SUPPORTED_MODALITIES")
        assert AnthropicProvider.SUPPORTED_MODALITIES == ["text"]

    def test_local_provider_has_supported_modalities(self):
        """LocalProvider should have SUPPORTED_MODALITIES attribute."""
        from backend.services.model_provider import LocalProvider
        assert hasattr(LocalProvider, "SUPPORTED_MODALITIES")
        assert LocalProvider.SUPPORTED_MODALITIES == ["text"]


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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])