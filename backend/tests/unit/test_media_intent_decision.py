import json

import pytest

from backend.services.decision_engine import (
    Decision,
    DecisionAction,
    DecisionEngine,
    MediaIntent,
)


def _decide_result(media_intent="video", media_brief="make an ad", confidence=0.9):
    args = {
        "action": "create_task",
        "rationale": "media request",
        "task_brief": "Make an ad",
        "confidence": confidence,
        "media_intent": media_intent,
        "media_brief": media_brief,
    }
    return {
        "tool_calls": [
            {
                "function": {
                    "name": "decide",
                    "arguments": json.dumps(args),
                }
            }
        ]
    }


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("video", MediaIntent.VIDEO),
        ("audio", MediaIntent.AUDIO),
        ("both", MediaIntent.BOTH),
        ("none", MediaIntent.NONE),
        ("bogus", MediaIntent.NONE),
        (None, MediaIntent.NONE),
    ],
)
def test_parse_media_intent(raw, expected):
    decision = DecisionEngine._parse(_decide_result(media_intent=raw))
    assert decision.media_intent is expected


def test_parse_media_brief_is_stripped():
    decision = DecisionEngine._parse(_decide_result(media_brief="  product ad  "))
    assert decision.media_brief == "product ad"


def test_parse_drops_media_brief_when_intent_is_none():
    decision = DecisionEngine._parse(
        _decide_result(media_intent="none", media_brief="ignored")
    )
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None


def test_parse_legacy_payload_defaults_to_none():
    result = {
        "tool_calls": [
            {
                "function": {
                    "name": "decide",
                    "arguments": json.dumps(
                        {
                            "action": "create_task",
                            "rationale": "r",
                            "confidence": 0.9,
                        }
                    ),
                }
            }
        ]
    }
    decision = DecisionEngine._parse(result)
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None


class _FakeAgent:
    id = "00001"
    agentium_id = "00001"
    agent_tier = "0xxxx"
    preferred_config_id = None


@pytest.mark.asyncio
async def test_low_confidence_fallback_clears_media_intent():
    async def fake_generate(*args, **kwargs):
        return _decide_result(media_intent="video", confidence=0.1)

    decision = await DecisionEngine().decide(
        _FakeAgent(), "make a video", db=None, _llm=fake_generate
    )
    assert decision.action is DecisionAction.REPLY
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None


@pytest.mark.asyncio
async def test_llm_error_fallback_clears_media_intent():
    async def boom(*args, **kwargs):
        raise RuntimeError("provider down")

    decision = await DecisionEngine().decide(
        _FakeAgent(), "make a video", db=None, _llm=boom
    )
    assert decision.action is DecisionAction.REPLY
    assert decision.media_intent is MediaIntent.NONE
    assert decision.media_brief is None
