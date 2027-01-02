from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

EXPECTED = {
    "openai": ["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna"],
    "anthropic": ["claude-opus-5-6", "claude-sonnet-5-6", "claude-fable-5-2", "claude-haiku-5-5"],
    "gemini": ["gemini-4-carbon", "gemini-3.8-flash", "gemini-helium", "gemini-3.5-flash-lite"],
    "groq": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
    "mistral": ["mistral-large-latest", "mistral-5-flash", "mistral-small-latest", "codestral-latest"],
    "together": ["deepseek-ai/DeepSeek-V4.1-Flash", "Qwen/Qwen3.8-27B", "meta-llama/Llama-3.3-70B-Instruct-Turbo"],
    "cohere": ["command-a-plus-05-2026", "command-a-03-2025"],
    "moonshot": ["kimi-k3.1-pro", "kimi-k3", "kimi-k3.2-flash"],
    "deepseek": ["deepseek-v4-pro", "deepseek-flash"],
    "azure_openai": ["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna"],
    "local": ["deepseek-r1", "llama3.3", "qwen3", "mistral"],
}

def test_provider_seeds_are_current():
    res = client.get("/api/v1/models/providers")
    assert res.status_code == 200
    by_name = {p["name"]: p for p in res.json()}
    for name, models in EXPECTED.items():
        assert by_name[name]["popular_models"] == models, name
