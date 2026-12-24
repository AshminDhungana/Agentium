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


def test_video_only_provider_does_not_set_image(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.LUMA, modality="video")
    result = user_has_video_audio_models(media_db, user_id)
    assert result["video"] is True
    assert result["audio"] is False
    assert result["image"] is False
    assert result["missing"] == ["audio", "image"]


def test_image_flag_from_comfyui_local(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.COMFYUI_LOCAL, modality="video")
    result = user_has_video_audio_models(media_db, user_id)
    assert result["video"] is True
    assert result["image"] is True
