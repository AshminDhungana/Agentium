"""Unit tests for the 24.2.2 media readiness helper."""

import uuid
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.models.database import Base
from backend.models.entities.user_config import (
    ConnectionStatus,
    ProviderType,
    UserModelConfig,
)
from backend.services import media_readiness as mr
from backend.services.decision_engine import MediaIntent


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


def _availability(video=False, audio=False, image=False):
    return {
        "video": video,
        "audio": audio,
        "image": image,
        "has_any": video or audio or image,
        "missing": [],
    }


@pytest.mark.parametrize(
    "value, expected",
    [
        (MediaIntent.VIDEO, "video"),
        ("AUDIO", "audio"),
        ("both", "both"),
        ("none", "none"),
        (None, "none"),
        ("unknown", "none"),
    ],
)
def test_normalize_media_intent(value, expected):
    assert mr.normalize_media_intent(value) == expected


@pytest.mark.parametrize(
    "intent, expected",
    [
        ("video", ("video",)),
        ("audio", ("audio",)),
        ("both", ("video", "audio")),
        ("none", ()),
        ("bogus", ()),
    ],
)
def test_get_required_modalities(intent, expected):
    assert mr.get_required_modalities(intent) == expected


def test_evaluate_none_does_not_touch_db():
    db = MagicMock()
    db.query.side_effect = AssertionError("no DB query expected")
    assert mr.evaluate_media_readiness(db, "user-1", "none") is None
    assert mr.evaluate_media_readiness(db, "user-1", None) is None


def test_video_intent_reports_missing_video_and_optional_image(monkeypatch):
    monkeypatch.setattr(
        mr,
        "user_has_video_audio_models",
        lambda db, user_id: _availability(video=False, audio=True, image=False),
    )
    readiness = mr.evaluate_media_readiness(MagicMock(), "user-1", "video")
    assert readiness == {
        "ready": False,
        "intent": "video",
        "required": ["video"],
        "available": {"video": False, "audio": True, "image": False},
        "missing": ["video"],
        "optional_missing": ["image"],
        "deep_links": {"video": "/models?modality=video"},
    }
    guidance = mr.format_missing_models_guidance(readiness)
    assert "video model" in guidance
    assert "/models?modality=video" in guidance


def test_audio_intent_does_not_report_optional_image(monkeypatch):
    monkeypatch.setattr(
        mr,
        "user_has_video_audio_models",
        lambda db, user_id: _availability(video=False, audio=False, image=False),
    )
    readiness = mr.evaluate_media_readiness(MagicMock(), "user-1", "audio")
    assert readiness["ready"] is False
    assert readiness["missing"] == ["audio"]
    assert readiness["optional_missing"] == []
    assert readiness["deep_links"] == {"audio": "/models?modality=audio"}


def test_ready_keeps_optional_image_note_without_guidance(monkeypatch):
    monkeypatch.setattr(
        mr,
        "user_has_video_audio_models",
        lambda db, user_id: _availability(video=True, audio=False, image=False),
    )
    readiness = mr.evaluate_media_readiness(MagicMock(), "user-1", "video")
    assert readiness["ready"] is True
    assert readiness["missing"] == []
    assert readiness["optional_missing"] == ["image"]
    assert readiness["deep_links"] == {}
    assert mr.format_missing_models_guidance(readiness) == ""


def test_both_requires_video_and_audio(monkeypatch):
    monkeypatch.setattr(
        mr,
        "user_has_video_audio_models",
        lambda db, user_id: _availability(video=True, audio=False, image=True),
    )
    readiness = mr.evaluate_media_readiness(MagicMock(), "user-1", "both")
    assert readiness["ready"] is False
    assert readiness["required"] == ["video", "audio"]
    assert readiness["missing"] == ["audio"]
    assert readiness["optional_missing"] == []
    assert readiness["deep_links"] == {"audio": "/models?modality=audio"}


def test_scope_uses_uuid_sovereign_and_null_configs(media_db):
    user_id = str(uuid.uuid4())
    _add(media_db, user_id, ProviderType.LUMA, modality="video")
    _add(media_db, "sovereign", ProviderType.ELEVENLABS, modality="audio")
    _add(media_db, None, ProviderType.COMFYUI_LOCAL, modality="video")

    readiness = mr.evaluate_media_readiness(media_db, user_id, "both")
    assert readiness["ready"] is True
    assert readiness["missing"] == []
    assert readiness["optional_missing"] == []
    assert readiness["available"] == {"video": True, "audio": True, "image": True}


def test_inactive_configs_do_not_satisfy_gate(media_db):
    user_id = str(uuid.uuid4())
    _add(
        media_db,
        user_id,
        ProviderType.LUMA,
        modality="video",
        status=ConnectionStatus.INACTIVE,
    )
    readiness = mr.evaluate_media_readiness(media_db, user_id, "video")
    assert readiness["ready"] is False
    assert readiness["missing"] == ["video"]
