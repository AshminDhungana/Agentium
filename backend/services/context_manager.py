"""
Context Window Management for Agentium.
Monitors token usage and triggers reincarnation when context approaches limits.
"""

from typing import Dict, Optional, List, Any
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ContextWindowStatus:
    """Current context window state."""
    agent_id: str
    current_tokens: int
    max_tokens: int
    usage_percentage: float
    warning_threshold: float  # e.g., 0.8 (80%)
    critical_threshold: float  # e.g., 0.95 (95%)
    session_messages: int
    is_critical: bool
    is_warning: bool


class ContextWindowManager:
    """
    Manages LLM context windows across agents.
    Triggers reincarnation when context approaches limits.
    """
    
    # Thresholds for reincarnation
    WARNING_THRESHOLD = 0.75  # 75% - start preparing
    CRITICAL_THRESHOLD = 0.90  # 90% - must reincarnate
    ABSOLUTE_MAX = 0.95  # 95% - hard stop
    
    # Token limits by model (approximate). Unknown models fall back to a
    # conservative large window; reincarnation then triggers only for genuinely
    # long conversations rather than on the first message.
    MODEL_LIMITS = {
        # OpenAI GPT-6 (1.05M)
        "gpt-6.3-astra": 1050000,
        "gpt-6.2-sol": 1050000,
        "gpt-6.1-terra": 1050000,
        "gpt-6-luna": 1050000,
        # Anthropic Claude 5.x (1M)
        "claude-opus-5-6": 1000000,
        "claude-sonnet-5-6": 1000000,
        "claude-fable-5-2": 1000000,
        "claude-haiku-5-5": 1000000,
        # Google Gemini (1M)
        "gemini-4-carbon": 1048576,
        "gemini-helium": 1048576,
        "gemini-3.8-flash": 1048576,
        "gemini-3.5-flash-lite": 1048576,
        # Groq
        "openai/gpt-oss-120b": 131072,
        "openai/gpt-oss-20b": 131072,
        "qwen/qwen3.8-27b": 131072,
        # DeepSeek V4 (1M)
        "deepseek-v4-pro": 1000000,
        "deepseek-flash": 1000000,
        # Moonshot Kimi K3 (1M)
        "kimi-k3.1-pro": 1000000,
        "kimi-k3": 1000000,
        "kimi-k3.2-flash": 1000000,
        # Cohere
        "command-a-03-2025": 256000,
        "command-a-plus-05-2026": 128000,
        # Qwen & Zhipu GLM (1M)
        "qwen3.8-max": 1000000,
        "qwen3.8-flash": 1000000,
        "glm-5.4": 1000000,
        "glm-5.3": 1000000,
        # Legacy (retained for existing configs)
        "gpt-4": 8192,
        "gpt-4-turbo": 128000,
        "gpt-4o": 128000,
        "gpt-3.5-turbo": 4096,
        "claude-3-opus": 200000,
        "claude-3-sonnet": 200000,
        "claude-2": 100000,
        "kimi-2.5-7b": 8192,
        "kimi-2.5": 32000,
        "deepseek-chat": 128000,
        "deepseek-reasoner": 64000,
        "llama-3": 8192,
        "mistral": 32000,
        "default": 128000
    }
    
    def __init__(self):
        """Init."""

        self.agent_contexts: Dict[str, Dict] = {}
    
    def register_agent(self, agent_id: str, model_name: str, initial_tokens: int = 0):
        """Register agent for context tracking."""
        max_tokens = self.MODEL_LIMITS.get(model_name, self.MODEL_LIMITS["default"])
        
        self.agent_contexts[agent_id] = {
            "model": model_name,
            "max_tokens": max_tokens,
            "current_tokens": initial_tokens,
            "total_tokens_processed": 0,
            "message_count": 0,
            "incarnation": 1,  # Track reincarnations
            "accumulated_wisdom": []  # Summaries from past lives
        }
    
    def update_usage(self, agent_id: str, tokens_used: int, messages_added: int = 1):
        """Record token usage from a conversation turn.

        ``tokens_used`` from an LLM provider is the TOTAL tokens of that single
        request (system prompt + history + reply) — i.e. the CURRENT size of the
        agent's rolling context window, not a delta. We therefore set
        ``current_tokens`` to this value (rather than accumulating it) so the
        critical/warning thresholds reflect the actual live context fill.
        """
        if agent_id not in self.agent_contexts:
            return None
        
        ctx = self.agent_contexts[agent_id]
        ctx["current_tokens"] = tokens_used
        ctx["total_tokens_processed"] = ctx.get("total_tokens_processed", 0) + tokens_used
        ctx["message_count"] += messages_added
        
        return self.check_status(agent_id)
    
    def check_status(self, agent_id: str) -> ContextWindowStatus:
        """Check current context window status."""
        if agent_id not in self.agent_contexts:
            return None
        
        ctx = self.agent_contexts[agent_id]
        current = ctx["current_tokens"]
        max_tok = ctx["max_tokens"]
        percentage = current / max_tok
        
        return ContextWindowStatus(
            agent_id=agent_id,
            current_tokens=current,
            max_tokens=max_tok,
            usage_percentage=percentage,
            warning_threshold=self.WARNING_THRESHOLD,
            critical_threshold=self.CRITICAL_THRESHOLD,
            session_messages=ctx["message_count"],
            is_critical=percentage >= self.CRITICAL_THRESHOLD,
            is_warning=percentage >= self.WARNING_THRESHOLD
        )
    
    def should_reincarnate(self, agent_id: str) -> bool:
        """Check if agent needs reincarnation due to context limits."""
        status = self.check_status(agent_id)
        if not status:
            return False
        return status.is_critical
    
    def prepare_for_reincarnation(self, agent_id: str) -> Dict[str, Any]:
        """
        Prepare context data for reincarnation.
        Returns accumulated wisdom and current state.
        """
        if agent_id not in self.agent_contexts:
            return {}
        
        ctx = self.agent_contexts[agent_id]
        
        return {
            "incarnation_number": ctx["incarnation"],
            "total_tokens_processed": ctx["total_tokens_processed"],
            "total_messages": ctx["message_count"],
            "accumulated_wisdom": ctx["accumulated_wisdom"],
            "model": ctx["model"]
        }
    
    def transfer_to_successor(self, old_id: str, new_id: str):
        """Transfer accumulated wisdom to reincarnated agent."""
        if old_id not in self.agent_contexts:
            return
        
        old_ctx = self.agent_contexts[old_id]
        
        # Register new agent with inherited wisdom
        self.agent_contexts[new_id] = {
            "model": old_ctx["model"],
            "max_tokens": old_ctx["max_tokens"],
            "current_tokens": 0,  # Fresh context
            "message_count": 0,
            "incarnation": old_ctx["incarnation"] + 1,
            "accumulated_wisdom": old_ctx["accumulated_wisdom"].copy()
        }
        
        # Clean up old agent context (but keep wisdom in DB via ethos)
        del self.agent_contexts[old_id]
    
    def add_wisdom(self, agent_id: str, summary: str, topics: List[str]):
        """Add summarized wisdom to accumulated knowledge."""
        if agent_id not in self.agent_contexts:
            return
        
        wisdom_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "incarnation": self.agent_contexts[agent_id]["incarnation"],
            "summary": summary,
            "topics": topics,
            "token_count": len(summary.split())  # Approximate
        }
        
        self.agent_contexts[agent_id]["accumulated_wisdom"].append(wisdom_entry)
    
    def get_stats(self, agent_id: str) -> Dict:
        """Get context statistics for agent."""
        if agent_id not in self.agent_contexts:
            return {}
        
        ctx = self.agent_contexts[agent_id]
        return {
            "current_tokens": ctx["current_tokens"],
            "max_tokens": ctx["max_tokens"],
            "usage_percent": (ctx["current_tokens"] / ctx["max_tokens"]) * 100,
            "incarnation": ctx["incarnation"],
            "wisdom_entries": len(ctx["accumulated_wisdom"]),
            "total_wisdom_tokens": sum(w["token_count"] for w in ctx["accumulated_wisdom"])
        }


# Singleton instance
context_manager = ContextWindowManager()