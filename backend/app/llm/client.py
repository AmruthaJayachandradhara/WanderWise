"""LLM client — the single interface the whole system calls.

Callers pass a tier ("small" or "large"), never a model name.
The PRIMARY provider is selected by config (Gemini default, Groq when
USE_GROQ_FALLBACK=True). Swapping the primary provider requires zero code
changes. Note this is separate from the FALLBACK path below: that's driven
by GROQ_API_KEY being set (see reliability/fallback.py), independent of
USE_GROQ_FALLBACK — Groq can be the fallback for a Gemini primary, the
primary itself, or both.

Phase 3 additions:
- Exponential backoff retry on transient transport errors (timeout, 429, 5xx)
- Provider/tier fallback when all retries are exhausted
- In-process circuit breaker to stop hammering a down dependency

Infra retry (this module) and quality retry (orchestrator/nodes/reflection.py)
are intentionally separate mechanisms:
  - Infra retry:    "the API was down" → retry the same call
  - Quality retry:  "the API responded but the answer was wrong" → critique + regenerate
"""

import logging
import time
from typing import Any

from langchain_core.messages import BaseMessage

from backend.app.config import settings
from backend.app.llm.base import LLMProvider, LLMResponse
from backend.app.observability.tracing import trace_metadata
from backend.app.reliability.circuit import CircuitBreaker
from backend.app.reliability.fallback import try_fallback
from backend.app.reliability.retry import is_rate_limit, with_retry

logger = logging.getLogger(__name__)


def _build_provider() -> LLMProvider:
    if settings.USE_GROQ_FALLBACK:
        from backend.app.llm.providers.groq import make_groq_provider
        logger.info("LLM provider: Groq (fallback)")
        return make_groq_provider()
    from backend.app.llm.providers.gemini import make_gemini_provider
    logger.info("LLM provider: Gemini (primary)")
    return make_gemini_provider()


class LLMClient:
    """Thin wrapper that resolves tier → model, records latency/tokens,
    and applies infra retry + fallback + circuit breaker."""

    def __init__(self) -> None:
        self._provider: LLMProvider = _build_provider()
        self._circuit = CircuitBreaker(
            failure_threshold=settings.LLM_CIRCUIT_FAILURE_THRESHOLD,
            cooldown_s=settings.LLM_CIRCUIT_COOLDOWN_S,
        )

    def complete(
        self,
        tier: str,
        messages: list[BaseMessage],
        *,
        config: dict[str, Any] | None = None,
        json_mode: bool = False,
        **opts: Any,
    ) -> LLMResponse:
        """Call the LLM for the given tier and return a structured response.

        In demo mode (Phase 6), replays from a recorded cassette instead of
        calling Gemini — the Gemini 1,500 RPD limit can never kill a live
        walkthrough. DEMO_RECORD additionally persists the real response.
        See backend/app/demo/.
        """
        from backend.app.config import settings

        if settings.DEMO_MODE and not settings.DEMO_RECORD:
            cached = self._complete_cassette(tier, messages)
            if cached is not None:
                return cached
            logger.warning("LLM demo cassette miss (tier=%s) — returning degraded stub", tier)
            return LLMResponse(
                text="",
                tier=tier,
                model="demo-miss",
                input_tokens=0,
                output_tokens=0,
                latency_ms=0.0,
                degraded=True,
                fallback_used="demo_cassette_miss",
            )

        response = self._complete_impl(
            tier, messages, config=config, json_mode=json_mode, **opts
        )

        if settings.DEMO_RECORD:
            self._cassette_store(tier, messages, response)

        return response

    def _cassette_keys(self, tier: str, messages: list[BaseMessage]) -> tuple[str, str]:
        from backend.app.demo.cassette import make_key

        serialized = [{"type": getattr(m, "type", ""), "content": m.content} for m in messages]
        key = make_key({"tier": tier, "messages": serialized})
        system = next((m.content for m in messages if getattr(m, "type", "") == "system"), "")
        fallback_key = make_key({"tier": tier, "system": system})
        return key, fallback_key

    def _complete_cassette(self, tier: str, messages: list[BaseMessage]) -> LLMResponse | None:
        from backend.app.demo.replay import replay

        key, fallback_key = self._cassette_keys(tier, messages)
        raw = replay("llm", key, fallback_key)
        if raw is None:
            return None
        return LLMResponse.model_validate(raw)

    def _cassette_store(self, tier: str, messages: list[BaseMessage], response: LLMResponse) -> None:
        from backend.app.demo.record import record

        key, _ = self._cassette_keys(tier, messages)
        record("llm", key, response.model_dump(mode="json"))

    def _complete_impl(
        self,
        tier: str,
        messages: list[BaseMessage],
        *,
        config: dict[str, Any] | None = None,
        json_mode: bool = False,
        **opts: Any,
    ) -> LLMResponse:
        """The original live-call path: retries with exponential backoff on
        transient failure, falls back (tier demotion -> Groq -> stub) on
        exhausted retries, and fast-fails to fallback if the circuit is open.
        """
        if json_mode:
            opts = {
                **opts,
                "model_kwargs": {
                    **opts.get("model_kwargs", {}),
                    "response_format": {"type": "json_object"},
                },
            }
        model = self._provider.resolve_model(tier)

        # Merge tier/model metadata into config for LangSmith trace visibility
        trace_cfg = trace_metadata(tier, model)
        if config:
            merged_meta = {**trace_cfg.get("metadata", {}), **config.get("metadata", {})}
            merged_tags = list({*trace_cfg.get("tags", []), *config.get("tags", [])})
            config = {**trace_cfg, **config, "metadata": merged_meta, "tags": merged_tags}
        else:
            config = trace_cfg

        degraded_flags: list[str] = []

        # Fast-fail if circuit is open
        if not self._circuit.allow_request():
            logger.warning("LLM call blocked by open circuit breaker (tier=%s)", tier)
            degraded_flags.append("circuit_open")
            return try_fallback(
                primary_provider=self._provider,
                tier=tier,
                messages=messages,
                config=config,
                degraded_flags=degraded_flags,
                **opts,
            )

        # Normal path: call with retry
        start = time.monotonic()
        try:
            ai_msg = with_retry(
                lambda: self._provider.complete(model, messages, config=config, **opts),
                attempts=settings.LLM_RETRY_ATTEMPTS,
                base_delay=settings.LLM_RETRY_BASE_DELAY,
            )
            self._circuit.record_success()
        except Exception as exc:
            # 429 quota exhaustion means "slow down", not "provider down".
            # Do NOT trip the circuit — that would block all calls for the
            # entire cooldown window, cascading one quota spike into a total
            # eval outage. Only 5xx (real provider failures) open the circuit.
            if is_rate_limit(exc):
                logger.warning(
                    "LLM call rate-limited after %d retries (tier=%s) — "
                    "trying fallback (circuit stays closed)",
                    settings.LLM_RETRY_ATTEMPTS,
                    tier,
                )
            else:
                self._circuit.record_failure()
                logger.warning(
                    "LLM call failed after %d retries (tier=%s): %s — trying fallback",
                    settings.LLM_RETRY_ATTEMPTS,
                    tier,
                    exc,
                )
            degraded_flags.append(f"retry_exhausted:{type(exc).__name__}")
            return try_fallback(
                primary_provider=self._provider,
                tier=tier,
                messages=messages,
                config=config,
                degraded_flags=degraded_flags,
                **opts,
            )

        latency_ms = (time.monotonic() - start) * 1000
        usage = getattr(ai_msg, "usage_metadata", {}) or {}
        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)

        logger.info(
            "LLM call tier=%s model=%s in=%d out=%d latency=%.0fms",
            tier,
            model,
            input_tokens,
            output_tokens,
            latency_ms,
        )

        return LLMResponse(
            text=ai_msg.content,
            tier=tier,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
        )


# Module-level singleton — import and use throughout the app
llm = LLMClient()
