import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.services import chat_context
from backend.services.tool_code_generation import ToolCodeGenerationService


@pytest.mark.asyncio
async def test_tool_code_generation_passes_codegen_effort(monkeypatch):
    service = ToolCodeGenerationService(db=None)
    fake_llm = AsyncMock(return_value={"content": "result = {'ok': True}"})
    service.llm_client.generate = fake_llm
    monkeypatch.setattr(service, "_get_agent", lambda agent_id: object())

    result = await service.generate("make a thing", "agent-1", tool_name="thing")
    assert result["tool_name"] == "thing"
    assert fake_llm.call_args.kwargs["thinking_effort"] == "medium"


@pytest.mark.asyncio
async def test_chat_context_summary_passes_none_effort(monkeypatch):
    rows = [SimpleNamespace(role="sovereign", content=f"message {i}") for i in range(6)]

    class _Query:
        def filter(self, *a, **k):
            return self

        def order_by(self, *a, **k):
            return self

        def all(self):
            return rows

    class _DB:
        def get_bind(self):
            raise RuntimeError("use fake session directly")

        def query(self, *a, **k):
            return _Query()

    fake_provider = SimpleNamespace(
        generate=AsyncMock(return_value={"content": json.dumps({"facts": ["x"]})})
    )

    async def fake_get_provider(user_id, config_id):
        return fake_provider

    from backend.services import model_provider as mp
    monkeypatch.setattr(mp.ModelService, "get_provider", fake_get_provider)
    monkeypatch.setattr(chat_context, "save_summary", AsyncMock())

    summary = await chat_context.summarize_history(_DB(), "user-1", "cfg-1")
    assert summary
    assert fake_provider.generate.call_args.kwargs["thinking_effort"] == "none"


def test_text_call_sites_carry_task_profiles():
    root = Path(__file__).resolve().parents[3]
    expected = {
        "backend/services/agent_orchestrator.py": [
            "thinking_effort=effort_for_task(task)",
            'thinking_effort=TASK_EFFORT["codegen"]',
        ],
        "backend/services/chat_service.py": ['thinking_effort=TASK_EFFORT["chat_tools"]'],
        "backend/api/routes/chat.py": ['thinking_effort=TASK_EFFORT["chat_stream"]'],
        "backend/services/auto_delegation_service.py": ['thinking_effort=TASK_EFFORT["auto_delegation"]'],
        "backend/services/skill_rag.py": [
            'thinking_effort=TASK_EFFORT["skill_rag"]',
            'thinking_effort=TASK_EFFORT["skill_creation"]',
        ],
        "backend/services/chat_context.py": ['thinking_effort=TASK_EFFORT["summarization"]'],
        "backend/services/ab_testing_service.py": ['thinking_effort=TASK_EFFORT["ab_test"]'],
        "backend/services/reincarnation_service.py": ['thinking_effort=TASK_EFFORT["reincarnation_summary"]'],
        "backend/services/tool_code_generation.py": ['thinking_effort=TASK_EFFORT["codegen"]'],
        "backend/models/entities/agents.py": ['thinking_effort=TASK_EFFORT["ethos_compression"]'],
        "backend/services/model_provider.py": ['thinking_effort=TASK_EFFORT["connection_test"]'],
    }
    for rel_path, needles in expected.items():
        source = (root / rel_path).read_text(encoding="utf-8")
        for needle in needles:
            assert needle in source, f"{rel_path} missing {needle}"
