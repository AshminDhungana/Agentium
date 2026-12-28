import pytest
from backend.core.tool_registry import ToolRegistry


def test_normalize_tier_variants():
    registry = ToolRegistry()
    assert registry.normalize_tier("00001") == "0xxxx"
    assert registry.normalize_tier("1xxxx") == "1xxxx"
    assert registry.normalize_tier("3") == "3xxxx"
    assert registry.normalize_tier("system") is None
    assert registry.normalize_tier("") is None
    assert registry.normalize_tier(None) is None


def test_is_authorized_checks_authorized_tiers():
    registry = ToolRegistry()
    # tool_creator is restricted to 0xxxx, 1xxxx
    ok, err = registry.is_authorized("tool_creator", "00001")
    assert ok is True
    assert err is None

    ok, err = registry.is_authorized("tool_creator", "1xxxx")
    assert ok is True
    assert err is None

    ok, err = registry.is_authorized("tool_creator", "30001")
    assert ok is False
    assert "3xxxx" in err
    assert "tool_creator" in err


def test_is_authorized_enforces_restricted_for_task():
    registry = ToolRegistry()
    # Even if a tool's authorized_tiers includes 3xxxx, RESTRICTED_FOR_TASK blocks it
    registry.register_tool(
        name="spawn_agent",
        description="Test spawn",
        function=lambda: {"status": "ok"},
        parameters={},
        authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx"],
    )
    ok, err = registry.is_authorized("spawn_agent", "30001")
    assert ok is False
    assert "restricted" in err.lower()

    ok, err = registry.is_authorized("spawn_agent", "20001")
    assert ok is True
    assert err is None


def test_list_tools_normalizes_tier_and_excludes_restricted():
    registry = ToolRegistry()
    registry.register_tool(
        name="create_task",
        description="Test create_task",
        function=lambda: {"status": "ok"},
        parameters={},
        authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx"],
    )
    tools = registry.list_tools("30001")
    assert "create_task" not in tools
    assert "tool_creator" not in tools
    assert "read_file" in tools


def test_execute_tool_denies_unauthorized_tier():
    registry = ToolRegistry()
    executed = {"called": False}

    def secret_tool():
        executed["called"] = True
        return {"status": "success"}

    registry.register_tool(
        name="head_only_sync",
        description="Head only",
        function=secret_tool,
        parameters={},
        authorized_tiers=["0xxxx"],
    )

    denied = registry.execute_tool("head_only_sync", agent_id="30001")
    assert denied["status"] == "error"
    assert denied["error"]["type"] == "tier_authorization_error"
    assert executed["called"] is False

    allowed = registry.execute_tool("head_only_sync", agent_id="00001")
    assert allowed["status"] == "success"
    assert executed["called"] is True


@pytest.mark.asyncio
async def test_execute_tool_async_denies_unauthorized_tier():
    from backend.core.tool_registry import tool_registry

    executed = {"called": False}

    def secret_tool():
        executed["called"] = True
        return {"status": "success"}

    tool_registry.register_tool(
        name="head_only_async",
        description="Head only",
        function=secret_tool,
        parameters={},
        authorized_tiers=["0xxxx"],
    )

    try:
        denied = await tool_registry.execute_tool_async("head_only_async", agent_id="30001")
        assert denied["status"] == "error"
        assert denied["error"]["type"] == "tier_authorization_error"
        assert executed["called"] is False

        allowed = await tool_registry.execute_tool_async("head_only_async", agent_id="00001")
        assert allowed["status"] == "success"
        assert executed["called"] is True
    finally:
        tool_registry.deregister_tool("head_only_async")


@pytest.mark.asyncio
async def test_run_tool_async_denies_unauthorized_agent():
    from backend.core.tool_registry import tool_registry
    from backend.core.tool_runner import run_tool_async

    called = {"flag": False}

    def restricted_fn():
        called["flag"] = True
        return {"status": "success"}

    tool_registry.register_tool(
        name="council_only_runner_test",
        description="Council only",
        function=restricted_fn,
        parameters={},
        authorized_tiers=["0xxxx", "1xxxx"],
    )

    try:
        res = await run_tool_async(
            "council_only_runner_test",
            {},
            called_by="30001",
            agent_id="30001",
            use_service=False,
        )
        assert res["status"] == "error"
        assert res["error"]["type"] == "tier_authorization_error"
        assert called["flag"] is False

        ok = await run_tool_async(
            "council_only_runner_test",
            {},
            called_by="10001",
            agent_id="10001",
            use_service=False,
        )
        assert ok["status"] == "success"
        assert called["flag"] is True
    finally:
        tool_registry.deregister_tool("council_only_runner_test")


def test_is_authorized_denies_empty_string_caller():
    registry = ToolRegistry()
    for bad_caller in ("", "   "):
        ok, err = registry.is_authorized("tool_creator", bad_caller)
        assert ok is False
        assert "empty" in err.lower()

    # None and 'system' remain allowed for legacy internal callers
    assert registry.is_authorized("tool_creator", None) == (True, None)
    assert registry.is_authorized("tool_creator", "system") == (True, None)
    assert registry.is_authorized("tool_creator", "SYSTEM") == (True, None)


def test_to_openai_and_anthropic_tools_normalize_and_filter_restricted():
    registry = ToolRegistry()
    registry.register_tool(
        name="dispatch_task",
        description="Test dispatch_task",
        function=lambda: {"status": "ok"},
        parameters={},
        authorized_tiers=["0xxxx", "1xxxx", "2xxxx", "3xxxx"],
    )

    openai_names = {t["function"]["name"] for t in registry.to_openai_tools("30001")}
    anthropic_names = {t["name"] for t in registry.to_anthropic_tools("30001")}

    assert "read_file" in openai_names
    assert "read_file" in anthropic_names
    assert "dispatch_task" not in openai_names
    assert "dispatch_task" not in anthropic_names
    assert "tool_creator" not in openai_names
    assert "tool_creator" not in anthropic_names


def test_tool_creation_service_execute_tool_denies_unauthorized_tier():
    from unittest.mock import MagicMock, patch
    from backend.core.tool_registry import tool_registry
    from backend.services.tool_creation_service import ToolCreationService

    called = {"flag": False}

    def head_only_svc_fn():
        called["flag"] = True
        return {"status": "success"}

    tool_registry.register_tool(
        name="head_only_svc_test",
        description="Head only service test",
        function=head_only_svc_fn,
        parameters={},
        authorized_tiers=["0xxxx"],
    )

    try:
        svc = ToolCreationService(MagicMock())
        with patch("backend.services.tool_creation_service.get_db_context") as mock_ctx:
            mock_db = MagicMock()
            mock_db.query.return_value.filter.return_value.first.return_value = None
            mock_ctx.return_value.__enter__.return_value = mock_db
            mock_ctx.return_value.__exit__.return_value = False

            denied = svc.execute_tool("head_only_svc_test", called_by="30001", kwargs={})
            assert denied["status"] == "error"
            assert denied["error"]["type"] == "tier_authorization_error"
            assert called["flag"] is False

            allowed = svc.execute_tool("head_only_svc_test", called_by="00001", kwargs={})
            assert allowed["status"] == "success"
            assert called["flag"] is True
    finally:
        tool_registry.deregister_tool("head_only_svc_test")
