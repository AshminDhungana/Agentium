"""Tests for Provider Credential Validation (Section 24.1.4)."""
import pytest
from backend.models.entities.user_config import ProviderType
from backend.services.model_provider import (
    ModelService,
    get_provider_capabilities,
)


class TestProviderCredentialValidation:
    """Test provider credential validation methods."""

    @pytest.mark.asyncio
    async def test_test_provider_credentials_text_provider(self):
        """Test credentials for a text provider (OpenAI) without key."""
        result = await ModelService.test_provider_credentials(ProviderType.OPENAI)
        # Should fail without API key but not crash
        assert "success" in result
        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_test_provider_credentials_video_provider(self):
        """Test credentials for a video provider (Luma) without key."""
        result = await ModelService.test_provider_credentials(ProviderType.LUMA)
        assert "success" in result
        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_test_provider_credentials_audio_provider(self):
        """Test credentials for an audio provider (ElevenLabs) without key."""
        result = await ModelService.test_provider_credentials(ProviderType.ELEVENLABS)
        assert "success" in result
        assert result["success"] is False
        assert "error" in result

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

    @pytest.mark.asyncio
    async def test_test_provider_credentials_edge_tts(self):
        """Test Edge TTS (no API key required)."""
        result = await ModelService.test_provider_credentials(ProviderType.EDGE_TTS)
        assert "success" in result
        # May succeed or fail depending on edge-tts package availability
        # Just verify it doesn't crash

    @pytest.mark.asyncio
    async def test_test_provider_credentials_kokoro(self):
        """Test Kokoro (local inference)."""
        result = await ModelService.test_provider_credentials(ProviderType.KOKORO)
        assert "success" in result
        # May succeed or fail depending on local server availability

    @pytest.mark.asyncio
    async def test_validate_provider_config_text_provider(self):
        """Test validate_provider_config for text provider."""
        result = await ModelService.validate_provider_config(ProviderType.OPENAI)
        assert "valid" in result
        assert "credential_test" in result
        assert "models" in result
        assert "pricing" in result
        assert "modalities" in result
        assert "supports_text" in result
        assert "supports_video" in result
        assert "supports_audio" in result

        # OpenAI supports text and audio
        assert result["supports_text"] is True
        assert result["supports_audio"] is True
        assert result["supports_video"] is False
        assert result["modalities"] == ["text", "audio"]

    @pytest.mark.asyncio
    async def test_validate_provider_config_video_provider(self):
        """Test validate_provider_config for video provider."""
        result = await ModelService.validate_provider_config(ProviderType.LUMA)
        assert result["valid"] is False  # No API key
        assert result["supports_video"] is True
        assert result["supports_text"] is False
        assert result["supports_audio"] is False
        assert result["modalities"] == ["video"]

    @pytest.mark.asyncio
    async def test_validate_provider_config_audio_provider(self):
        """Test validate_provider_config for audio provider (ElevenLabs) without key."""
        result = await ModelService.validate_provider_config(ProviderType.ELEVENLABS)
        assert result["valid"] is False
        assert result["supports_audio"] is True
        assert result["supports_text"] is False
        assert result["supports_video"] is False
        assert result["modalities"] == ["audio"]
        assert "credential_test" in result
        assert result["credential_test"]["success"] is False

    @pytest.mark.asyncio
    async def test_validate_provider_config_replicate(self):
        """Test validate_provider_config for multi-modal provider (Replicate)."""
        result = await ModelService.validate_provider_config(ProviderType.REPLICATE)
        assert result["valid"] is False  # No API key
        assert result["supports_video"] is True
        assert result["supports_audio"] is True
        assert result["supports_text"] is False
        assert set(result["modalities"]) == {"video", "audio"}
        assert result["supports_image"] is True
        assert result["supports_native_audio"] is False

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

    @pytest.mark.asyncio
    async def test_validate_provider_config_edge_tts(self):
        """Test validate_provider_config for Edge TTS."""
        result = await ModelService.validate_provider_config(ProviderType.EDGE_TTS)
        assert result["supports_audio"] is True
        assert result["supports_text"] is False
        assert result["supports_video"] is False
        assert result["modalities"] == ["audio"]

    @pytest.mark.asyncio
    async def test_validate_provider_config_kokoro(self):
        """Test validate_provider_config for Kokoro."""
        result = await ModelService.validate_provider_config(ProviderType.KOKORO)
        assert result["supports_audio"] is True
        assert result["supports_text"] is False
        assert result["supports_video"] is False
        assert result["modalities"] == ["audio"]

    @pytest.mark.asyncio
    async def test_validate_provider_config_includes_all_modalities(self):
        """Test that validate_provider_config includes correct modality info for all provider types."""
        # Test a few representative providers
        test_cases = [
            (ProviderType.OPENAI, ["text", "audio"], True, False, True),
            (ProviderType.ANTHROPIC, ["text"], True, False, False),
            (ProviderType.LUMA, ["video"], False, True, False),
            (ProviderType.RUNWAY, ["video"], False, True, False),
            (ProviderType.ELEVENLABS, ["audio"], False, False, True),
            (ProviderType.KOKORO, ["audio"], False, False, True),
            (ProviderType.REPLICATE, ["video", "audio"], False, True, True),
        ]

        for provider, expected_modalities, exp_text, exp_video, exp_audio in test_cases:
            result = await ModelService.validate_provider_config(provider)
            assert set(result["modalities"]) == set(expected_modalities), f"Modalities mismatch for {provider}"
            assert result["supports_text"] == exp_text, f"supports_text mismatch for {provider}"
            assert result["supports_video"] == exp_video, f"supports_video mismatch for {provider}"
            assert result["supports_audio"] == exp_audio, f"supports_audio mismatch for {provider}"

    def test_get_provider_capabilities_structure(self):
        """Test that get_provider_capabilities returns expected structure."""
        caps = get_provider_capabilities(ProviderType.OPENAI)
        assert "modalities" in caps
        assert "supports_text" in caps
        assert "supports_video" in caps
        assert "supports_audio" in caps
        assert "supports_image" in caps
        assert "supports_native_audio" in caps
        assert "provider_class" in caps
        assert "requires_api_key" in caps

        assert caps["supports_text"] is True
        assert caps["supports_audio"] is True
        assert caps["supports_video"] is False
        assert caps["supports_image"] is False
        assert caps["supports_native_audio"] is False

    @pytest.mark.asyncio
    async def test_test_provider_credentials_returns_consistent_structure(self):
        """Test that test_provider_credentials returns consistent structure for all providers."""
        providers_to_test = [
            ProviderType.OPENAI,
            ProviderType.LUMA,
            ProviderType.ELEVENLABS,
            ProviderType.EDGE_TTS,
        ]

        for provider in providers_to_test:
            result = await ModelService.test_provider_credentials(provider)
            assert "success" in result, f"Missing 'success' for {provider}"
            assert isinstance(result["success"], bool), f"'success' not bool for {provider}"
            if not result["success"]:
                assert "error" in result, f"Missing 'error' for failed {provider}"


class TestCredentialValidationAPI:
    """Test the credential validation API request/response models."""

    def test_test_provider_credentials_request_model(self):
        """Test TestProviderCredentialsRequest model."""
        from backend.api.routes.models import TestProviderCredentialsRequest

        request = TestProviderCredentialsRequest(
            provider="openai",
            api_key="test-key",
            api_base_url="https://api.openai.com/v1",
        )
        assert request.provider == ProviderType.OPENAI
        assert request.api_key == "test-key"
        assert request.api_base_url == "https://api.openai.com/v1"

    def test_validate_provider_config_request_model(self):
        """Test ValidateProviderConfigRequest model."""
        from backend.api.routes.models import ValidateProviderConfigRequest

        request = ValidateProviderConfigRequest(
            provider="luma",
            api_key="test-key",
            default_model="ray-2",
        )
        assert request.provider == ProviderType.LUMA
        assert request.api_key == "test-key"
        assert request.default_model == "ray-2"

    def test_provider_validation_response_model(self):
        """Test ProviderValidationResponse model."""
        from backend.api.routes.models import ProviderValidationResponse, TestResult

        response = ProviderValidationResponse(
            valid=True,
            credential_test=TestResult(success=True, message="OK"),
            models=["model-1", "model-2"],
            pricing={"model-1": {"input_per_1m": 1.0, "output_per_1m": 2.0}},
            modalities=["text"],
            supports_text=True,
            supports_video=False,
            supports_audio=False,
        )
        assert response.valid is True
        assert response.credential_test.success is True
        assert response.supports_text is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])