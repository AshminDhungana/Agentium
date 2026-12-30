"""Media model readiness helpers for the chat/task pre-check gate (24.2.2)."""

from typing import Any, Dict, Optional, Tuple

from backend.services.model_provider import user_has_video_audio_models

_REQUIRED_MODALITIES: Dict[str, Tuple[str, ...]] = {
    "video": ("video",),
    "audio": ("audio",),
    "both": ("video", "audio"),
}


def normalize_media_intent(value: Any) -> str:
    """Normalize a MediaIntent enum or string to video/audio/both/none."""
    if value is None:
        return "none"
    raw = getattr(value, "value", value)
    intent = str(raw or "none").strip().lower()
    return intent if intent in ("video", "audio", "both") else "none"


def get_required_modalities(media_intent: str) -> Tuple[str, ...]:
    """Return the model modalities required to fulfill a media intent."""
    return _REQUIRED_MODALITIES.get(normalize_media_intent(media_intent), ())


def evaluate_media_readiness(
    db: Any, user_id: Any, media_intent: Any
) -> Optional[Dict[str, Any]]:
    """Return structured model-readiness metadata, or None for non-media intents."""
    intent = normalize_media_intent(media_intent)
    if intent == "none":
        return None

    required = get_required_modalities(intent)
    availability = user_has_video_audio_models(db, user_id)
    available = {
        "video": bool(availability.get("video", False)),
        "audio": bool(availability.get("audio", False)),
        "image": bool(availability.get("image", False)),
    }
    missing = [m for m in required if not available.get(m, False)]
    optional_missing = (
        ["image"] if "video" in required and not available["image"] else []
    )
    deep_links = {
        modality: f"/models?modality={modality}"
        for modality in missing
        if modality in ("video", "audio")
    }
    return {
        "ready": not missing,
        "intent": intent,
        "required": list(required),
        "available": available,
        "missing": missing,
        "optional_missing": optional_missing,
        "deep_links": deep_links,
    }


def format_missing_models_guidance(readiness: Optional[Dict[str, Any]]) -> str:
    """Format a deterministic guidance line for missing required modalities."""
    if not readiness or readiness.get("ready"):
        return ""
    missing = [m for m in readiness.get("missing", []) if m in ("video", "audio")]
    if not missing:
        return ""
    links = readiness.get("deep_links") or {}
    parts = []
    for modality in missing:
        link = links.get(modality, f"/models?modality={modality}")
        parts.append(f"no active {modality} model is configured. Add one at {link}")
    return "⚠️ **Media model setup required:** " + "; ".join(parts) + " and try again."
