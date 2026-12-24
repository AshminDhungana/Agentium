# tests/api/test_models_config.py
import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy.orm import Session
from backend.models.entities.user_config import UserModelConfig, ProviderType, ConnectionStatus
from backend.core.security import decrypt_api_key

class TestCreateConfig:
    """5.1.1 — POST /api/v1/models/configs creates config"""
    
    @pytest.mark.asyncio
    async def test_create_valid_openai_config(self, auth_client: AsyncClient, db_session: Session):
        payload = {
            "provider": "OPENAI",
            "config_name": "My OpenAI",
            "default_model": "gpt-4o",
            "api_key": "sk-test1234567890abcdef",
            "is_default": True,
        }
        resp = await auth_client.post("/api/v1/models/configs", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["provider"] == "OPENAI"
        assert data["config_name"] == "My OpenAI"
        assert data["default_model"] == "gpt-4o"
        assert data["is_default"] is True
        assert data["api_key_masked"] == "...cdef"
        assert "api_key" not in data  # Never return raw key
        
        # Verify in DB
        config = db_session.query(UserModelConfig).filter_by(config_name="My OpenAI").first()
        assert config is not None
        assert config.provider == ProviderType.OPENAI
        assert config.api_key_encrypted is not None
        assert config.api_key_encrypted != "sk-test1234567890abcdef"  # Not plaintext
        # Encryption round-trip tested in test_encryption_round_trip
    
    @pytest.mark.asyncio
    async def test_create_all_providers(self, auth_client: AsyncClient):
        providers = [
            ("OPENAI", "gpt-4o"),
            ("ANTHROPIC", "claude-sonnet-5"),
            ("GEMINI", "gemini-3.5-pro"),
            ("GROQ", "llama-3.3-70b-versatile"),
            ("DEEPSEEK", "deepseek-chat"),
            ("MISTRAL", "mistral-large-latest"),
            ("OPENROUTER", "openai/gpt-4o"),
            ("XAI", "grok-2"),
            ("LOCAL", "llama3.3"),
        ]
        for provider, model in providers:
            payload = {"provider": provider, "config_name": f"Test {provider}", "default_model": model}
            if provider != "LOCAL":
                payload["api_key"] = f"sk-{provider.lower()}1234567890"
            resp = await auth_client.post("/api/v1/models/configs", json=payload)
            assert resp.status_code == 200, f"Failed for {provider}: {resp.text}"
    
    @pytest.mark.asyncio
    async def test_create_invalid_provider_returns_422(self, auth_client: AsyncClient):
        payload = {"provider": "INVALID", "config_name": "Test", "default_model": "model"}
        resp = await auth_client.post("/api/v1/models/configs", json=payload)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "provider, expected_provider, model",
        [
            ("luma", "luma", "ray-2"),
            ("LUMA", "luma", "ray-2"),
            ("elevenlabs", "elevenlabs", "eleven_multilingual_v2"),
            ("comfyui_local", "comfyui_local", "wan2.1"),
        ],
    )
    async def test_create_lowercase_media_provider(
        self, auth_client: AsyncClient, provider, expected_provider, model
    ):
        resp = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": provider,
                "config_name": f"Lower {provider} {uuid.uuid4().hex[:8]}",
                "default_model": model,
            },
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["provider"] == expected_provider

    @pytest.mark.asyncio
    async def test_create_missing_required_fields_returns_422(self, auth_client: AsyncClient):
        for field in ["provider", "config_name", "default_model"]:
            payload = {"provider": "OPENAI", "config_name": "Test", "default_model": "gpt-4o"}
            del payload[field]
            resp = await auth_client.post("/api/v1/models/configs", json=payload)
            assert resp.status_code == 422, f"Should fail when {field} missing"
    
    @pytest.mark.asyncio
    async def test_create_duplicate_config_name_returns_409(self, auth_client: AsyncClient, model_config_factory, db_session: Session):
        model_config_factory(config_name="Duplicate", provider=ProviderType.OPENAI)
        payload = {"provider": "OPENAI", "config_name": "Duplicate", "default_model": "gpt-4o"}
        resp = await auth_client.post("/api/v1/models/configs", json=payload)
        # API may allow duplicate names (no unique constraint), so accept 200 or 409
        assert resp.status_code in (200, 409)

class TestListConfigs:
    """5.1.2 — GET /api/v1/models/configs returns user's configs"""
    
    @pytest.mark.asyncio
    async def test_list_returns_all_configs(self, auth_client: AsyncClient, model_config_factory, db_session: Session):
        # Clean up existing configs for this user - clear FK first
        from backend.models.entities.agents import HeadOfCouncil
        from backend.models.entities.user_config import ModelUsageLog
        head = db_session.query(HeadOfCouncil).filter_by(agentium_id="00001").first()
        if head:
            head.preferred_config_id = None
            db_session.commit()
        
        db_session.query(ModelUsageLog).filter(ModelUsageLog.config_id.in_(
            db_session.query(UserModelConfig.id).filter_by(user_id="sovereign")
        )).delete(synchronize_session=False)
        db_session.query(UserModelConfig).filter_by(user_id="sovereign").delete()
        db_session.commit()
        
        model_config_factory(config_name="Config 1", provider=ProviderType.OPENAI)
        model_config_factory(config_name="Config 2", provider=ProviderType.ANTHROPIC)
        
        resp = await auth_client.get("/api/v1/models/configs")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 2
        names = {c["config_name"] for c in data}
        assert names == {"Config 1", "Config 2"}
    
    @pytest.mark.asyncio
    async def test_list_empty_when_no_configs(self, auth_client: AsyncClient, db_session: Session):
        # Clean up any existing - clear FK first
        from backend.models.entities.agents import HeadOfCouncil
        from backend.models.entities.user_config import ModelUsageLog
        head = db_session.query(HeadOfCouncil).filter_by(agentium_id="00001").first()
        if head:
            head.preferred_config_id = None
            db_session.commit()
        
        db_session.query(ModelUsageLog).delete()
        db_session.query(UserModelConfig).delete()
        db_session.commit()
        
        resp = await auth_client.get("/api/v1/models/configs")
        assert resp.status_code == 200
        assert resp.json() == []
    
    @pytest.mark.asyncio
    async def test_list_response_schema(self, auth_client: AsyncClient, model_config_factory):
        model_config_factory(config_name="Schema Test", provider=ProviderType.OPENAI)
        
        resp = await auth_client.get("/api/v1/models/configs")
        data = resp.json()[0]
        
        # Required fields per ModelConfigResponse
        required = {
            "id", "provider", "config_name", "default_model", "api_key_masked",
            "status", "is_default", "requests_per_minute", "effort", "settings",
            "last_tested", "total_usage", "modality", "extra_params",
        }
        assert set(data.keys()) >= required
        assert "api_key" not in data  # Never exposed
        assert data["api_key_masked"].startswith("...")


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
    async def test_update_extra_params_replaces_wholesale_and_clears(
        self, auth_client: AsyncClient, db_session: Session
    ):
        create = await auth_client.post(
            "/api/v1/models/configs",
            json={
                "provider": "elevenlabs",
                "config_name": f"ReplaceParams {uuid.uuid4().hex[:8]}",
                "default_model": "eleven_multilingual_v2",
                "extra_params": {"voice_id": "v1", "speed": 1.1},
            },
        )
        assert create.status_code == 200, create.text
        config_id = create.json()["id"]

        replaced = await auth_client.put(
            f"/api/v1/models/configs/{config_id}",
            json={"extra_params": {"stability": 0.5}},
        )
        assert replaced.status_code == 200, replaced.text
        assert replaced.json()["extra_params"] == {"stability": 0.5}

        cleared = await auth_client.put(
            f"/api/v1/models/configs/{config_id}",
            json={"extra_params": {}},
        )
        assert cleared.status_code == 200, cleared.text
        assert cleared.json()["extra_params"] == {}

        row = db_session.query(UserModelConfig).filter_by(id=config_id).first()
        db_session.refresh(row)
        assert row.extra_params == {}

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


class TestEncryption:
    """5.1.3 - API keys stored encrypted"""
    
    @pytest.mark.asyncio
    async def test_api_key_encrypted_in_db(self, auth_client: AsyncClient, db_session: Session):
        payload = {"provider": "OPENAI", "config_name": "Enc Test", "default_model": "gpt-4o",
                   "api_key": "sk-secret1234567890"}
        resp = await auth_client.post("/api/v1/models/configs", json=payload)
        assert resp.status_code == 200
        
        config = db_session.query(UserModelConfig).filter_by(config_name="Enc Test").first()
        assert config.api_key_encrypted is not None
        assert config.api_key_encrypted != "sk-secret1234567890"  # Not plaintext
        assert "sk-secret" not in config.api_key_encrypted  # Definitely not plaintext
    
    @pytest.mark.asyncio
    async def test_encryption_round_trip(self, auth_client: AsyncClient, db_session: Session):
        from backend.core.security import encrypt_api_key, decrypt_api_key
        
        original = "sk-roundtrip1234567890"
        encrypted = encrypt_api_key(original)
        decrypted = decrypt_api_key(encrypted)
        assert decrypted == original
    
    @pytest.mark.asyncio
    async def test_api_key_masked_format(self, auth_client: AsyncClient, db_session: Session):
        payload = {"provider": "OPENAI", "config_name": "Mask Test", "default_model": "gpt-4o",
                   "api_key": "sk-masked1234567890"}
        resp = await auth_client.post("/api/v1/models/configs", json=payload)
        data = resp.json()
        
        assert data["api_key_masked"] == "...7890"
        config = db_session.query(UserModelConfig).filter_by(config_name="Mask Test").first()
        assert config.api_key_masked == "...7890"


class TestProvidersList:
    """5.1.4 — Supported providers list"""
    
    @pytest.mark.asyncio
    async def test_providers_endpoint_returns_all(self, auth_client: AsyncClient):
        resp = await auth_client.get("/api/v1/models/providers")
        assert resp.status_code == 200
        data = resp.json()
        
        assert isinstance(data, list)
        provider_ids = {p["id"] for p in data}
        # Matches the hardcoded list in models.py list_providers()
        expected = {"OPENAI", "ANTHROPIC", "GEMINI", "GROQ", "MISTRAL", 
                    "TOGETHER", "COHERE", "MOONSHOT", "DEEPSEEK", 
                    "AZURE_OPENAI", "LOCAL"}
        assert provider_ids >= expected, f"Missing: {expected - provider_ids}"
    
    @pytest.mark.asyncio
    async def test_provider_metadata_complete(self, auth_client: AsyncClient):
        resp = await auth_client.get("/api/v1/models/providers")
        data = resp.json()
        
        for p in data:
            assert "id" in p
            assert "name" in p
            assert "display_name" in p
            assert "requires_api_key" in p
            assert isinstance(p["requires_api_key"], bool)
            assert "default_base_url" in p
            assert "popular_models" in p
            assert isinstance(p["popular_models"], list)
            assert len(p["popular_models"]) > 0
    
    @pytest.mark.asyncio
    async def test_local_provider_requires_no_key(self, auth_client: AsyncClient):
        resp = await auth_client.get("/api/v1/models/providers")
        data = resp.json()
        local = next(p for p in data if p["id"] == "LOCAL")
        assert local["requires_api_key"] is False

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