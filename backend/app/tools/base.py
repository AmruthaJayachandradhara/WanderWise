"""Uniform tool contract.

Every tool in WanderWise implements BaseTool. The contract guarantees:
  - Typed input/output (Pydantic schemas).
  - A declared latency budget.
  - A run() method that NEVER raises — upstream failures return a degraded
    ToolResult so the orchestrator can handle them gracefully.

This is the template RAG retriever, Duffel, and booking tools will copy.
"""

import logging
import time
import typing
from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

logger = logging.getLogger(__name__)

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)


class ToolResult(BaseModel, Generic[OutputT]):
    """Wrapper returned by every tool's run() method."""

    success: bool
    degraded: bool = False       # True when the upstream API was unavailable
    data: OutputT | None = None  # Populated on success
    error: str | None = None     # Human-readable error on failure
    latency_ms: float = 0.0


class BaseTool(ABC, Generic[InputT, OutputT]):
    """Abstract base every WanderWise tool inherits from."""

    # Subclasses declare their expected maximum latency
    latency_budget_s: float = 10.0

    @abstractmethod
    def _run(self, input: InputT) -> OutputT:  # noqa: A002
        """Execute the tool. May raise on upstream failure."""

    def run(self, input: InputT) -> ToolResult[OutputT]:  # noqa: A002
        """Execute the tool; catch any exception and return a degraded result.

        In demo mode (Phase 6), swaps the network call for a cassette
        lookup keyed on this tool's class + input — see
        backend/app/demo/. DEMO_RECORD runs the real call and additionally
        persists the result; DEMO_MODE skips the real call entirely.
        """
        from backend.app.config import settings

        if settings.DEMO_MODE and not settings.DEMO_RECORD:
            return self._run_cassette(input)

        result = self._run_live(input)

        if settings.DEMO_RECORD:
            self._cassette_store(input, result)

        return result

    def _run_live(self, input: InputT) -> ToolResult[OutputT]:  # noqa: A002
        start = time.monotonic()
        try:
            data = self._run(input)
            latency_ms = (time.monotonic() - start) * 1000
            return ToolResult(success=True, data=data, latency_ms=latency_ms)
        except Exception as exc:
            latency_ms = (time.monotonic() - start) * 1000
            logger.warning(
                "%s failed after %.0fms: %s",
                self.__class__.__name__,
                latency_ms,
                exc,
            )
            return ToolResult(
                success=False,
                degraded=True,
                error=str(exc),
                latency_ms=latency_ms,
            )

    def _output_model(self) -> type[BaseModel] | None:
        """The concrete OutputT class, read off this tool's _run() annotation
        (e.g. WeatherTool._run(...) -> WeatherForecast) so a cassette-stored
        dict can be rehydrated into the same Pydantic model live calls
        return — callers rely on attribute access (result.data.offers)."""
        hints = typing.get_type_hints(type(self)._run)
        model = hints.get("return")
        return model if isinstance(model, type) and issubclass(model, BaseModel) else None

    def _cassette_namespace(self) -> str:
        return f"tool:{self.__class__.__name__}"

    def _cassette_keys(self, input: InputT) -> tuple[str, str]:  # noqa: A002
        from backend.app.demo.cassette import make_key

        payload = input.model_dump(mode="json")
        key = make_key(payload)
        fallback_key = make_key({"tool": self.__class__.__name__})
        return key, fallback_key

    def _run_cassette(self, input: InputT) -> ToolResult[OutputT]:  # noqa: A002
        from backend.app.demo.replay import replay

        key, fallback_key = self._cassette_keys(input)
        raw = replay(self._cassette_namespace(), key, fallback_key)
        if raw is None:
            return ToolResult(
                success=False,
                degraded=True,
                error=f"demo cassette miss: {self.__class__.__name__}",
            )
        if not raw.get("success"):
            return ToolResult(
                success=False,
                degraded=raw.get("degraded", True),
                error=raw.get("error"),
            )
        data_cls = self._output_model()
        data = data_cls.model_validate(raw["data"]) if data_cls and raw.get("data") is not None else raw.get("data")
        return ToolResult(success=True, data=data, latency_ms=raw.get("latency_ms", 0.0))

    def _cassette_store(self, input: InputT, result: ToolResult[OutputT]) -> None:  # noqa: A002
        from backend.app.demo.record import record

        key, _ = self._cassette_keys(input)
        record(self._cassette_namespace(), key, result.model_dump(mode="json"))
