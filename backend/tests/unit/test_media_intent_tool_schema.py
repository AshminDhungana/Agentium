from backend.core.llm_client import LLMClient
from backend.core.tool_registry import ToolRegistry


def test_tool_registry_decide_has_media_fields():
    tools = ToolRegistry().to_openai_tools("0xxxx")
    decide = next(t for t in tools if t["function"]["name"] == "decide")
    params = decide["function"]["parameters"]
    props = params["properties"]

    assert props["media_intent"]["enum"] == ["none", "video", "audio", "both"]
    assert props["media_brief"]["type"] == "string"
    assert "media_intent" not in params["required"]
    assert "media_brief" not in params["required"]


def test_llm_client_decision_tool_has_media_fields():
    params = LLMClient.DECISION_TOOL["function"]["parameters"]
    props = params["properties"]

    assert props["media_intent"]["enum"] == ["none", "video", "audio", "both"]
    assert "media_brief" in props
    assert "media_intent" not in params["required"]
    assert "media_brief" not in params["required"]
