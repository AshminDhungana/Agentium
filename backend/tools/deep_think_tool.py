"""
DeepThinkTool — Universal extended reasoning for all agents on all providers.

Routing:
  - Scan ACTIVE model configs ordered by priority then default flag.
  - Pick the first config whose provider/model supports native reasoning and
    whose effort ceiling is not ``none``; call
    ``provider.generate(thinking_effort="high")`` on the unified provider
    path (Anthropic, OpenAI-compatible, Gemini, ...).
  - Otherwise fall back to a structured XML chain-of-thought prompt on the
    highest-priority ACTIVE config.

Returns a normalised ThinkingResult dict so callers never need to know
which path executed.

Registered in ToolRegistry as 'deep_think'.
Authorized for ALL agent tiers (0xxxx–6xxxx).
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from backend.services.reasoning_policy import (
    TASK_EFFORT,
    cap_effort,
    get_thinking_capability,
)

logger = logging.getLogger(__name__)

# ── CoT scaffold injected as a system-prompt addendum for non-native paths ────
COT_SYSTEM_ADDENDUM = """

Before answering, reason through the problem inside <thinking> tags.
Structure your thinking as:
  <thinking>
    <understand>Restate the problem in your own words</understand>
    <decompose>Break it into sub-problems or decision points</decompose>
    <consider>List at least 3 approaches, angles, or options</consider>
    <evaluate>Weigh trade-offs and risks for each</evaluate>
    <decide>State your chosen approach and the reason</decide>
  </thinking>

Then provide your final answer OUTSIDE the tags.
Be exhaustive inside <thinking>. The quality of your reasoning matters
more than the length of your final answer.
"""


class DeepThinkTool:
    """
    Provider-agnostic deep reasoning tool.

    Registered in ToolRegistry as 'deep_think'.
    Available to all agent tiers (0xxxx–6xxxx).

    execute() signature is intentionally **kwargs-friendly so the tool
    executor can inject 'db' and 'agent_id' without breaking callers
    that don't supply them.
    """

    TOOL_NAME        = "deep_think"
    AUTHORIZED_TIERS = ["0xxxx", "1xxxx", "2xxxx", "3xxxx", "4xxxx", "5xxxx", "6xxxx"]

    # ── Public entry-point ─────────────────────────────────────────────────────

    async def execute(
        self,
        problem: str,
        context: Optional[str] = None,
        budget_tokens: int = 8000,
        agent_id: Optional[str] = None,
        db=None,
        **_kwargs,                         # absorb any extra injected kwargs
    ) -> Dict[str, Any]:
        """
        Run extended/deep thinking on `problem`.

        Args:
            problem:       The question, task, or decision to reason through.
            context:       Optional background context or constraints.
            budget_tokens: Output token headroom hint (4096–32000).  Provider
                           reasoning effort is chosen by the reasoning policy,
                           not by this budget.
            agent_id:      Calling agent's ID — used for usage logging.
            db:            SQLAlchemy session injected by tool_creation_service.
                           Required for model-config lookup; if None the tool
                           falls back to a prompt-only CoT scaffold.

        Returns a dict with keys:
            thinking_text  – raw reasoning scratchpad
            conclusion     – final answer / decision
            confidence     – 0.0–1.0 self-reported heuristic
            provider_path  – "anthropic_native" | "provider_reasoning" | "cot_prompt" | "no_config" | "error"
            model_used     – model identifier string
            tokens_used    – integer
            latency_ms     – integer
            status         – "success" | "error"
            error          – str | None
        """
        start = time.monotonic()

        # ── 1. Pick active model configs from DB ───────────────────────────────
        configs = self._pick_configs(db) if db is not None else []

        # ── 2. Route to best available path ───────────────────────────────────
        try:
            if not configs:
                result = self._run_cot_no_config(problem, context)
            else:
                native_cfg = None
                for cfg in configs:
                    cap = get_thinking_capability(cfg.provider, cfg.default_model)
                    if cap is None:
                        continue
                    effective = cap_effort(
                        getattr(cfg, "effort", "none"),
                        TASK_EFFORT["deep_think"],
                    )
                    if effective != "none":
                        native_cfg = cfg
                        break

                chosen = native_cfg or configs[0]
                result = await self._run_provider(
                    config=chosen,
                    problem=problem,
                    context=context,
                    agent_id=agent_id,
                    budget_tokens=budget_tokens,
                    use_native=native_cfg is not None,
                )

        except Exception as exc:
            logger.exception("[DeepThinkTool] execution error: %s", exc)
            return {
                "thinking_text": "",
                "conclusion":    f"Deep thinking failed: {exc}",
                "confidence":    0.0,
                "provider_path": "error",
                "model_used":    "none",
                "tokens_used":   0,
                "latency_ms":    int((time.monotonic() - start) * 1000),
                "status":        "error",
                "error":         str(exc),
            }

        result["latency_ms"] = int((time.monotonic() - start) * 1000)
        result["status"]     = "success"
        result["error"]      = None
        return result

    # ── Private: config selection ──────────────────────────────────────────────

    def _pick_configs(self, db) -> list:
        """
        Return ACTIVE UserModelConfigs ordered by priority then default flag.
        Returns [] on any DB error — the tool then falls back to no_config.
        """
        try:
            from backend.models.entities.user_config import (
                UserModelConfig,
                ConnectionStatus,
            )

            return (
                db.query(UserModelConfig)
                .filter(UserModelConfig.status == ConnectionStatus.ACTIVE)
                .order_by(
                    UserModelConfig.priority.asc(),
                    UserModelConfig.is_default.desc(),
                )
                .all()
            )
        except Exception as exc:
            logger.warning("[DeepThinkTool] DB config lookup failed: %s", exc)
            return []

    # ── Private: unified provider path ─────────────────────────────────────────

    async def _run_provider(
        self,
        config,
        problem: str,
        context: Optional[str],
        agent_id: Optional[str],
        budget_tokens: int,
        use_native: bool,
    ) -> Dict[str, Any]:
        from backend.services.model_provider import PROVIDERS

        provider_cls = PROVIDERS.get(config.provider)
        if provider_cls is None:
            raise ValueError(f"No provider class for {config.provider}")

        provider = provider_cls(config)
        max_tokens = max(4096, min(int(budget_tokens) + 2000, 32000))

        if use_native:
            system = context or "You are a careful, thorough reasoning assistant."
            result = await provider.generate(
                system_prompt=system,
                user_message=problem,
                max_tokens=max_tokens,
                thinking_effort=TASK_EFFORT["deep_think"],
                agentium_id=agent_id or "system",
            )
            thinking_text = result.get("thinking_text") or ""
            conclusion = result.get("content") or ""
            from backend.models.entities.user_config import ProviderType

            is_anthropic = getattr(config.provider, "value", config.provider) == ProviderType.ANTHROPIC.value
            return {
                "thinking_text": thinking_text,
                "conclusion":    conclusion,
                "confidence":    self._estimate_confidence(thinking_text, conclusion),
                "provider_path": "anthropic_native" if is_anthropic else "provider_reasoning",
                "model_used":    result.get("model") or config.default_model,
                "tokens_used":   result.get("tokens_used", 0),
            }

        system = (
            (context or "You are a careful reasoning assistant.")
            + COT_SYSTEM_ADDENDUM
        )
        result = await provider.generate(
            system_prompt=system,
            user_message=problem,
            max_tokens=max_tokens,
            temperature=0.3,
            thinking_effort="none",
            agentium_id=agent_id or "system",
        )
        raw = result.get("content", "")
        thinking_txt = self._extract_thinking_xml(raw)
        conclusion = self._strip_thinking_xml(raw).strip()

        return {
            "thinking_text": thinking_txt,
            "conclusion":    conclusion,
            "confidence":    self._estimate_confidence(thinking_txt, conclusion),
            "provider_path": "cot_prompt",
            "model_used":    result.get("model") or config.default_model,
            "tokens_used":   result.get("tokens_used", 0),
        }

    # ── Private: last-resort — no DB / no configs ──────────────────────────────

    def _run_cot_no_config(self, problem: str, context: Optional[str]) -> Dict[str, Any]:
        """
        Returns the CoT scaffold as thinking_text so the calling agent can
        embed it in its own next prompt if it wants structured reasoning.
        """
        scaffold = (
            f"{COT_SYSTEM_ADDENDUM.strip()}\n\nProblem to reason through:\n{problem}"
        )
        return {
            "thinking_text": scaffold,
            "conclusion":    (
                "No active model config found. "
                "Embed the thinking scaffold in your next prompt for structured CoT."
            ),
            "confidence":    0.0,
            "provider_path": "no_config",
            "model_used":    "none",
            "tokens_used":   0,
        }

    # ── Private: helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _extract_thinking_xml(text: str) -> str:
        import re
        m = re.search(r"<thinking>(.*?)</thinking>", text, re.DOTALL)
        return m.group(1).strip() if m else ""

    @staticmethod
    def _strip_thinking_xml(text: str) -> str:
        import re
        return re.sub(r"<thinking>.*?</thinking>", "", text, flags=re.DOTALL)

    @staticmethod
    def _estimate_confidence(thinking: str, conclusion: str) -> float:
        """
        Lightweight zero-latency heuristic.
        Longer + more structured thinking → higher score.
        Does NOT call an LLM.
        """
        if not thinking and not conclusion:
            return 0.0
        length_score = min(len(thinking) / 2000, 1.0) * 0.5
        structure    = 0.3 if ("<decide>" in thinking or "therefore" in thinking.lower()) else 0.0
        has_concl    = 0.2 if len(conclusion) > 50 else 0.0
        return round(min(length_score + structure + has_concl, 1.0), 2)


# ── Module-level singleton (imported by tool_registry.py) ─────────────────────
deep_think_tool = DeepThinkTool()
