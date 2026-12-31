"""
Unified LLM Client for Agentium.

Centralises:
  - retry with exponential backoff
  - provider failover
  - per-provider circuit breaker integration
  - automatic token / cost tracking

All service modules should use LLMClient instead of calling
ModelService directly.
"""

import asyncio
import logging
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, Any, Optional, List, Callable, Awaitable

from sqlalchemy.orm import Session

from backend.services.model_provider import ModelService
from backend.services.reasoning_policy import TASK_EFFORT
from backend.services.api_key_manager import api_key_manager
from backend.services.provider_rate_limiter import provider_rate_limiter

from backend.services.structured_logging import get_structured_logger
from sqlalchemy.orm.exc import ObjectDeletedError, DetachedInstanceError
logger = get_structured_logger(__name__)


class ErrorTier(str, Enum):
    TRANSIENT = "transient"
    RATE_LIMITED = "rate_limited"
    PERMANENT_KEY_FAILURE = "permanent_key_failure"
    UNKNOWN = "unknown"


@dataclass
class ProviderRetryHints:
    """Provider-specific retry guidance extracted from an exception."""
    should_retry: bool
    retry_after: Optional[float] = None
    error_tier: ErrorTier = ErrorTier.UNKNOWN
    is_permanent: bool = False


@dataclass
class ProviderErrorResult:
    """Structured result when all retries + fallbacks exhausted."""
    success: bool = False
    error: str = ""
    error_tier: ErrorTier = ErrorTier.UNKNOWN
    attempted_configs: List[str] = field(default_factory=list)
    errors_per_config: Dict[str, List[str]] = field(default_factory=dict)
    total_attempts: int = 0
    timestamp: datetime = field(default_factory=datetime.utcnow)


class ProviderExhaustedError(RuntimeError):
    """Raised when all provider configs and retries are exhausted."""
    def __init__(self, message: str, result: ProviderErrorResult):
        super().__init__(message)
        self.result = result


# Typed SDK exceptions (hard deps, but guarded for test environments)
try:
    from openai import (
        RateLimitError as OpenAIRateLimitError,
        AuthenticationError as OpenAIAuthenticationError,
        APIConnectionError as OpenAIConnectionError,
        APITimeoutError as OpenAITimeoutError,
        InternalServerError as OpenAIInternalError,
        APIStatusError as OpenAIStatusError,
    )
except Exception:  # pragma: no cover
    OpenAIRateLimitError = OpenAIAuthenticationError = OpenAIConnectionError = \
        OpenAITimeoutError = OpenAIInternalError = OpenAIStatusError = Exception

try:
    from anthropic import (
        RateLimitError as AnthropicRateLimitError,
        AuthenticationError as AnthropicAuthenticationError,
        PermissionDeniedError as AnthropicPermissionDeniedError,
        APIConnectionError as AnthropicConnectionError,
        APITimeoutError as AnthropicTimeoutError,
        InternalServerError as AnthropicInternalError,
    )
except Exception:  # pragma: no cover
    AnthropicRateLimitError = AnthropicAuthenticationError = AnthropicPermissionDeniedError = \
        AnthropicConnectionError = AnthropicTimeoutError = AnthropicInternalError = Exception

try:
    from google.api_core import exceptions as gexc
except Exception:  # pragma: no cover
    gexc = None


# Circuit breaker constants
_CB_CLOSED = "closed"
_CB_OPEN = "open"
_CB_HALF_OPEN = "half_open"
_CB_FAILURE_THRESHOLD = 5
_CB_RECOVERY_SECONDS = 60


class ProviderCircuitBreaker:
    """Per-config circuit breaker.

    Phase 19.3 (Task 16): the single source of truth for a config's health is
    now ``APIKeyManager`` (DB-backed ``UserModelConfig.status`` / cooldown).
    ``can_execute()`` delegates there; the in-process counters below are kept
    only as a fallback when the manager is unavailable (no DB session) and for
    ``get_metrics()``. Both layers update together via ``record_success`` /
    ``record_failure`` so they never disagree.
    """

    def __init__(self, config_id: Optional[str] = None) -> None:
        self._config_id = config_id
        self.state = _CB_CLOSED
        self.consecutive_failures = 0
        self.last_failure_at: Optional[datetime] = None
        self.total_success = 0
        self.total_failure = 0

    def record_success(self) -> None:
        self.state = _CB_CLOSED
        self.consecutive_failures = 0
        self.total_success += 1
        # Keep the manager's health in lock-step (recover from ERROR/cooldown).
        if self._config_id:
            try:
                api_key_manager.mark_key_success(self._config_id)
            except Exception:
                pass

    def record_failure(self) -> None:
        self.consecutive_failures += 1
        self.last_failure_at = datetime.utcnow()
        self.total_failure += 1
        if self.consecutive_failures >= _CB_FAILURE_THRESHOLD:
            self.state = _CB_OPEN

    def can_execute(self) -> bool:
        # Merged source of truth: APIKeyManager DB-backed health.
        if self._config_id:
            try:
                return api_key_manager.is_config_healthy(self._config_id)
            except Exception:
                # Fallback to in-process state if the manager can't be reached.
                pass
        if self.state == _CB_CLOSED:
            return True
        if self.state == _CB_OPEN:
            if self.last_failure_at and (
                datetime.utcnow() - self.last_failure_at
            ).total_seconds() > _CB_RECOVERY_SECONDS:
                self.state = _CB_HALF_OPEN
                self.consecutive_failures = 0
                return True
            return False
        return True

    def get_metrics(self) -> Dict[str, Any]:
        return {
            "config_id": self._config_id,
            "state": self.state,
            "consecutive_failures": self.consecutive_failures,
            "total_success": self.total_success,
            "total_failure": self.total_failure,
        }


# Bound the combined retry budget across layers: 1 primary + up to this many
# fallbacks, each retried max_retries+1 times => (1+MAX_FALLBACK_CONFIGS)*(
# max_retries+1) provider calls per generate() call (4*3 = 12).
MAX_FALLBACK_CONFIGS = 3


class LLMClient:
    """Unified client for all LLM interactions."""

    _circuit_breakers: Dict[str, ProviderCircuitBreaker] = {}
    MAX_FALLBACK_CONFIGS = MAX_FALLBACK_CONFIGS

    def __init__(self, db: Optional[Session] = None, *,
                 max_retries: int = 2,
                 base_retry_delay: float = 1.0,
                 max_retry_delay: float = 30.0):
        self.db = db
        self.max_retries = max_retries
        self.base_retry_delay = base_retry_delay
        self.max_retry_delay = max_retry_delay

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_cb(self, config_id: Optional[str]) -> ProviderCircuitBreaker:
        key = config_id or "default"
        if key not in LLMClient._circuit_breakers:
            LLMClient._circuit_breakers[key] = ProviderCircuitBreaker(config_id)
        return LLMClient._circuit_breakers[key]

    def classify_error(self, exc: Exception) -> ErrorTier:
        """Map an exception to a resilience tier using typed SDK exceptions first."""
        # --- Permanent key failure: 401/403/402, bad key, quota ---
        permanent_types = (
            OpenAIAuthenticationError, AnthropicAuthenticationError,
            AnthropicPermissionDeniedError,
        )
        if gexc is not None:
            permanent_types = permanent_types + (gexc.Unauthenticated, gexc.PermissionDenied)
        if isinstance(exc, permanent_types):
            return ErrorTier.PERMANENT_KEY_FAILURE
        msg = str(exc).lower()
        if any(s in msg for s in ("invalid api key", "incorrect api key", "insufficient_quota",
                                  "authentication", "401", "403", "402")):
            return ErrorTier.PERMANENT_KEY_FAILURE

        # --- Rate limited: 429 ---
        if isinstance(exc, (OpenAIRateLimitError, AnthropicRateLimitError)) or \
           (gexc is not None and isinstance(exc, gexc.ResourceExhausted)):
            return ErrorTier.RATE_LIMITED
        if "rate limit" in msg or "429" in msg or "too many requests" in msg:
            return ErrorTier.RATE_LIMITED

        # --- Transient: timeouts / 5xx / connection ---
        transient_types = (
            OpenAIConnectionError, OpenAITimeoutError, OpenAIInternalError,
            AnthropicConnectionError, AnthropicTimeoutError, AnthropicInternalError,
        )
        if gexc is not None:
            transient_types = transient_types + (gexc.DeadlineExceeded, gexc.ServiceUnavailable,
                                                 gexc.InternalServerError)
        if isinstance(exc, transient_types):
            return ErrorTier.TRANSIENT
        if any(s in msg for s in ("timeout", "connection", "temporarily",
                                  "server error", "503", "502", "504")):
            return ErrorTier.TRANSIENT

        return ErrorTier.UNKNOWN

    async def _delay(self, attempt: int, retry_after: Optional[float] = None) -> None:
        """Full-jitter backoff with optional Retry-After floor (hybrid strategy)."""
        base_delay = min(self.max_retry_delay, self.base_retry_delay * (2 ** attempt))
        upper = max(base_delay, retry_after or 0)  # Hybrid: max of both
        delay = random.uniform(0, upper)
        logger.debug("LLMClient backoff: attempt=%d retry_after=%.2f sleep=%.2fs", 
                     attempt, retry_after or 0, delay)
        await asyncio.sleep(delay)

    async def _track_tokens_and_cost(
        self, result: Dict[str, Any], config_id: str, agentium_id: str
    ) -> None:
        try:
            cost = result.get("cost_usd", 0.0)
            tokens = result.get("tokens_used", 0)
            try:
                api_key_manager.record_spend(config_id, cost, tokens, db=self.db)
            except Exception:
                try:
                    api_key_manager.record_spend(config_id, cost, tokens)
                except Exception:
                    pass
            try:
                from backend.services.idle_governance import token_optimizer
                token_optimizer.update_token_count(
                    agent_id=agentium_id, tokens_used=tokens
                )
            except Exception:
                pass
        except Exception as exc:
            logger.debug("Token tracking failed (non-fatal): %s", exc)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate(
        self,
        agent,
        user_message: str,
        *,
        user_id: str = "sovereign",
        config_id: Optional[str] = None,
        system_prompt_override: Optional[str] = None,
        max_retries: Optional[int] = None,
        fallback_configs: Optional[List[str]] = None,
        thinking_effort: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Generate a response from an LLM with retry, failover, and CB integration."""
        _max_retries = max_retries if max_retries is not None else self.max_retries
        if config_id:
            primary_config = config_id
        elif agent:
            try:
                primary_config = getattr(agent, "preferred_config_id", None)
            except (ObjectDeletedError, DetachedInstanceError):
                # Agent was deleted or detached (e.g., in tests with patched sessions);
                # fall back to no primary config
                primary_config = None
        else:
            primary_config = None

        configs_to_try: List[Optional[str]] = [primary_config]
        if fallback_configs:
            for fb in fallback_configs:
                if fb not in configs_to_try:
                    configs_to_try.append(fb)

        # Bound the combined budget: 1 primary + up to MAX_FALLBACK_CONFIGS.
        configs_to_try = configs_to_try[:1 + LLMClient.MAX_FALLBACK_CONFIGS]

        last_error: Optional[Exception] = None
        try:
            agentium_id = getattr(agent, "agentium_id", "system")
        except (ObjectDeletedError, DetachedInstanceError):
            # Agent was deleted or detached (e.g., in tests with patched sessions);
            # fall back to "system" identifier
            agentium_id = "system"
        attempted_configs: List[str] = []
        errors_per_config: Dict[str, List[str]] = {}
        total_attempts = 0
        last_tier = ErrorTier.UNKNOWN

        for attempt_config_id in configs_to_try:
            effective_config_id = attempt_config_id or "default"
            if effective_config_id not in attempted_configs:
                attempted_configs.append(effective_config_id)
            errors_per_config.setdefault(effective_config_id, [])

            if attempt_config_id:
                cb = self._get_cb(attempt_config_id)
                if not cb.can_execute():
                    logger.warning(
                        "LLMClient: Circuit breaker OPEN for config %s, skipping",
                        attempt_config_id,
                    )
                    continue

            for attempt in range(_max_retries + 1):
                total_attempts += 1
                try:
                    result = await ModelService.generate_with_agent(
                        agent=agent,
                        user_message=user_message,
                        user_id=user_id,
                        config_id=attempt_config_id,
                        system_prompt_override=system_prompt_override,
                        thinking_effort=thinking_effort,
                        **kwargs,
                    )
                    cb = self._get_cb(effective_config_id)
                    cb.record_success()
                    await self._track_tokens_and_cost(result, effective_config_id, agentium_id)
                    result["provider_config_id"] = effective_config_id
                    return result

                except Exception as exc:
                    last_error = exc
                    errors_per_config[effective_config_id].append(str(exc))
                    tier = self.classify_error(exc)

                    # Query provider retry hints if available
                    hints: Optional[ProviderRetryHints] = None
                    try:
                        p_call = ModelService.get_provider(user_id, attempt_config_id)
                        if asyncio.iscoroutine(p_call) or hasattr(p_call, "__await__"):
                            provider_inst = await p_call
                        else:
                            provider_inst = p_call
                        if provider_inst and hasattr(provider_inst, "get_retry_hints"):
                            hints = provider_inst.get_retry_hints(exc)
                    except Exception:
                        pass

                    retry_after: Optional[float] = None
                    should_retry: bool = False
                    is_permanent: bool = False

                    if hints:
                        if hints.error_tier != ErrorTier.UNKNOWN:
                            tier = hints.error_tier
                        retry_after = hints.retry_after
                        should_retry = hints.should_retry
                        is_permanent = hints.is_permanent
                    else:
                        is_permanent = (tier is ErrorTier.PERMANENT_KEY_FAILURE)
                        should_retry = (tier is ErrorTier.RATE_LIMITED or tier is ErrorTier.TRANSIENT)

                    last_tier = tier

                    # Task 18: feed the per-provider 429 counter so the dashboard
                    # shows a live rate-limit rate per config.
                    if tier is ErrorTier.RATE_LIMITED:
                        try:
                            await provider_rate_limiter.record_rate_limited(
                                effective_config_id)
                        except Exception:
                            pass
                    logger.warning(
                        "LLMClient.generate: %s on config %s (attempt %d/%d): %s",
                        tier.value, attempt_config_id, attempt + 1, _max_retries + 1, exc,
                    )
                    # Permanent key failure: never retry a dead key — rotate now.
                    if tier is ErrorTier.PERMANENT_KEY_FAILURE or is_permanent:
                        try:
                            api_key_manager.mark_key_failed(
                                effective_config_id, str(exc), is_permanent=True, db=self.db)
                        except Exception:
                            pass
                        cb = self._get_cb(effective_config_id)
                        cb.record_failure()
                        break  # immediate rotation to next config, no delay
                    cb = self._get_cb(effective_config_id)
                    cb.record_failure()
                    if attempt < _max_retries and should_retry:
                        await self._delay(attempt, retry_after)
                        continue
                    else:
                        break

        if last_error:
            result_obj = ProviderErrorResult(
                success=False,
                error=str(last_error),
                error_tier=last_tier,
                attempted_configs=attempted_configs,
                errors_per_config=errors_per_config,
                total_attempts=total_attempts,
            )
            msg = (
                f"LLMClient.generate exhausted all {len(configs_to_try)} provider(s) "
                f"and {_max_retries} retries. Last error: {last_error}"
            )
            raise ProviderExhaustedError(msg, result_obj) from last_error
        raise RuntimeError("LLMClient.generate: No providers available and no error captured")

    async def generate_with_tools(
        self,
        agent,
        user_message: str,
        *,
        db,
        config_id: Optional[str] = None,
        system_prompt_override: Optional[str] = None,
        agent_tier: Optional[str] = None,
        task_id: Optional[str] = None,
        max_tool_iterations: int = 10,
        max_retries: Optional[int] = None,
        fallback_configs: Optional[List[str]] = None,
        history: Optional[List[Dict[str, str]]] = None,
        on_delta: Optional[Callable[[str], Awaitable[None]]] = None,
        cancel_event: Optional[asyncio.Event] = None,
        on_tool_start: Optional[Callable[[List[Dict], int], Awaitable[None]]] = None,
        thinking_effort: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Tool-aware generation with retry, failover, and CB integration."""
        _max_retries = max_retries if max_retries is not None else self.max_retries
        if config_id:
            primary_config = config_id
        elif agent:
            try:
                primary_config = getattr(agent, "preferred_config_id", None)
            except (ObjectDeletedError, DetachedInstanceError):
                # Agent was deleted or detached (e.g., in tests with patched sessions);
                # fall back to no primary config
                primary_config = None
        else:
            primary_config = None

        configs_to_try: List[Optional[str]] = [primary_config]
        if fallback_configs:
            for fb in fallback_configs:
                if fb not in configs_to_try:
                    configs_to_try.append(fb)

        # Bound the combined budget: 1 primary + up to MAX_FALLBACK_CONFIGS.
        configs_to_try = configs_to_try[:1 + LLMClient.MAX_FALLBACK_CONFIGS]

        last_error: Optional[Exception] = None
        try:
            agentium_id = getattr(agent, "agentium_id", "system")
        except (ObjectDeletedError, DetachedInstanceError):
            # Agent was deleted or detached (e.g., in tests with patched sessions);
            # fall back to "system" identifier
            agentium_id = "system"
        attempted_configs: List[str] = []
        errors_per_config: Dict[str, List[str]] = {}
        total_attempts = 0
        last_tier = ErrorTier.UNKNOWN

        for attempt_config_id in configs_to_try:
            effective_config_id = attempt_config_id or "default"
            if effective_config_id not in attempted_configs:
                attempted_configs.append(effective_config_id)
            errors_per_config.setdefault(effective_config_id, [])

            if attempt_config_id:
                cb = self._get_cb(attempt_config_id)
                if not cb.can_execute():
                    logger.warning(
                        "LLMClient: Circuit breaker OPEN for config %s, skipping",
                        attempt_config_id,
                    )
                    continue

            for attempt in range(_max_retries + 1):
                total_attempts += 1
                try:
                    result = await ModelService.generate_with_agent_tools(
                        agent=agent,
                        user_message=user_message,
                        db=db,
                        config_id=attempt_config_id,
                        system_prompt_override=system_prompt_override,
                        agent_tier=agent_tier,
                        task_id=task_id,
                        max_tool_iterations=max_tool_iterations,
                        history=history,
                        on_delta=on_delta,
                        on_tool_start=on_tool_start,
                        cancel_event=cancel_event,
                        channel="text",
                        thinking_effort=thinking_effort,
                        **kwargs,
                    )
                    cb = self._get_cb(effective_config_id)
                    cb.record_success()
                    await self._track_tokens_and_cost(result, effective_config_id, agentium_id)
                    result["provider_config_id"] = effective_config_id
                    return result

                except Exception as exc:
                    last_error = exc
                    errors_per_config[effective_config_id].append(str(exc))
                    tier = self.classify_error(exc)

                    # Query provider retry hints if available
                    hints: Optional[ProviderRetryHints] = None
                    try:
                        p_call = ModelService.get_provider("sovereign", attempt_config_id)
                        if asyncio.iscoroutine(p_call) or hasattr(p_call, "__await__"):
                            provider_inst = await p_call
                        else:
                            provider_inst = p_call
                        if provider_inst and hasattr(provider_inst, "get_retry_hints"):
                            hints = provider_inst.get_retry_hints(exc)
                    except Exception:
                        pass

                    retry_after: Optional[float] = None
                    should_retry: bool = False
                    is_permanent: bool = False

                    if hints:
                        if hints.error_tier != ErrorTier.UNKNOWN:
                            tier = hints.error_tier
                        retry_after = hints.retry_after
                        should_retry = hints.should_retry
                        is_permanent = hints.is_permanent
                    else:
                        is_permanent = (tier is ErrorTier.PERMANENT_KEY_FAILURE)
                        should_retry = (tier is ErrorTier.RATE_LIMITED or tier is ErrorTier.TRANSIENT)

                    last_tier = tier

                    # Task 18: feed the per-provider 429 counter so the dashboard
                    # shows a live rate-limit rate per config.
                    if tier is ErrorTier.RATE_LIMITED:
                        try:
                            await provider_rate_limiter.record_rate_limited(
                                effective_config_id)
                        except Exception:
                            pass
                    logger.warning(
                        "LLMClient.generate_with_tools: %s on config %s (attempt %d/%d): %s",
                        tier.value, attempt_config_id, attempt + 1, _max_retries + 1, exc,
                    )
                    # Permanent key failure: never retry a dead key — rotate now.
                    if tier is ErrorTier.PERMANENT_KEY_FAILURE or is_permanent:
                        try:
                            api_key_manager.mark_key_failed(
                                effective_config_id, str(exc), is_permanent=True, db=self.db)
                        except Exception:
                            pass
                        cb = self._get_cb(effective_config_id)
                        cb.record_failure()
                        break  # immediate rotation to next config, no delay
                    cb = self._get_cb(effective_config_id)
                    cb.record_failure()
                    if attempt < _max_retries and should_retry:
                        await self._delay(attempt, retry_after)
                        continue
                    else:
                        break

        if last_error:
            result_obj = ProviderErrorResult(
                success=False,
                error=str(last_error),
                error_tier=last_tier,
                attempted_configs=attempted_configs,
                errors_per_config=errors_per_config,
                total_attempts=total_attempts,
            )
            msg = (
                f"LLMClient.generate_with_tools exhausted all {len(configs_to_try)} provider(s) "
                f"and {_max_retries} retries. Last error: {last_error}"
            )
            raise ProviderExhaustedError(msg, result_obj) from last_error
        raise RuntimeError(
            "LLMClient.generate_with_tools: No providers available and no error captured"
        )

    DECISION_TOOL = {
        "type": "function",
        "function": {
            "name": "decide",
            "description": "Decide what action this agent should take for the user message.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "reply", "create_task", "spawn_agent",
                            "dispatch_task", "vote", "delegate",
                        ],
                    },
                    "rationale": {"type": "string"},
                    "target_tier": {"type": ["string", "null"]},
                    "task_brief": {"type": ["string", "null"]},
                    "tools_considered": {
                        "type": "array", "items": {"type": "string"},
                    },
                    "confidence": {"type": "number"},
                    "media_intent": {
                        "type": "string",
                        "enum": ["none", "video", "audio", "both"],
                        "description": (
                            "Media creation intent. Use 'video', 'audio', or 'both' only "
                            "when the user asks to create/generate video or audio "
                            "(including from uploaded attachments). Use 'none' for "
                            "analysis, editing, transcription, or unrelated requests."
                        ),
                    },
                    "media_brief": {
                        "type": ["string", "null"],
                        "description": (
                            "Short description of the requested media creation when "
                            "media_intent is not 'none'."
                        ),
                    },
                },
                "required": ["action", "rationale", "confidence"],
            },
        },
    }

    async def decide(
        self,
        agent,
        user_message: str,
        *,
        db,
        config_id: Optional[str] = None,
        agent_tier: Optional[str] = None,
        available_tools: Optional[list] = None,
        thinking_effort: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Constrained decision call: forces the model to emit a `decide` tool call."""
        effort = thinking_effort if thinking_effort is not None else TASK_EFFORT["routing"]
        system_prompt = (
            "You are a routing decider for an agent in a hierarchical AI council. "
            "Given the message and the list of available tools, choose the single best "
            "action. Use `create_task`/`dispatch_task`/`delegate` only when concrete "
            "execution work is requested. Use `reply` for questions, chit-chat, or when "
            "uncertain. Available tools: "
            + ", ".join(t.get("function", {}).get("name", "?") for t in (available_tools or []))
            + " Also classify media_intent ('none'|'video'|'audio'|'both') and, when "
            "not 'none', media_brief: use video/audio/both only when the user asks "
            "to create/generate video or audio (from the prompt or uploaded "
            "attachments); use none for analysis, editing, transcription, or "
            "unrelated requests."
        )
        return await self.generate_with_tools(
            agent,
            user_message,
            db=db,
            config_id=config_id,
            system_prompt_override=system_prompt,
            agent_tier=agent_tier,
            max_tool_iterations=1,
            thinking_effort=effort,
            **{"tools": [self.DECISION_TOOL], "tool_choice": {"type": "function", "function": {"name": "decide"}}},
        )

    def get_circuit_breaker_metrics(self, config_id: Optional[str] = None) -> Dict[str, Any]:
        """Return CB metrics for one config or all configured configs."""
        if config_id:
            cb = self._get_cb(config_id)
            return {config_id: cb.get_metrics()}
        return {
            cid: cb.get_metrics()
            for cid, cb in LLMClient._circuit_breakers.items()
        }

    @classmethod
    def reset_circuit_breaker(cls, config_id: str) -> None:
        """Manually reset a circuit breaker (e.g. from admin endpoint)."""
        if config_id in cls._circuit_breakers:
            cls._circuit_breakers[config_id] = ProviderCircuitBreaker()