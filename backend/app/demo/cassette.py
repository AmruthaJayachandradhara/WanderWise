"""Deterministic key/value store backing demo record/replay.

A cassette is one flat JSON file: {namespace: {key: value}}. Namespaces
keep the five seams (tool, llm, rag_retrieve, booking, fx) from colliding.

Two-level key strategy, chosen by each seam's own key builder: a primary
key over the full serialized call (exact match), and a looser fallback key
over just the invariant part of the call (e.g. a tool's class name, or an
LLM call's system prompt) so small drift in call arguments degrades to
"close enough" instead of a hard miss.
"""

import hashlib
import json
import logging
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def make_key(payload: Any) -> str:
    """Stable, order-independent key over a JSON-serializable payload."""
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


class Cassette:
    """Namespaced key -> value store persisted as one JSON file.

    Lazily loaded on first access and thread-safe enough for FastAPI's
    default single-worker deployment (the confirmation gate's in-memory
    checkpointer already constrains this app to one worker — see
    orchestrator/graph.py).
    """

    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._data: dict[str, dict[str, Any]] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            if self._path.exists():
                try:
                    self._data = json.loads(self._path.read_text())
                except Exception as exc:
                    logger.warning(
                        "cassette: failed to load %s (%s) — starting empty", self._path, exc
                    )
                    self._data = {}
            else:
                logger.warning(
                    "cassette: %s does not exist yet — run scripts/capture_demo_fixture.py "
                    "with DEMO_RECORD=true first",
                    self._path,
                )
            self._loaded = True

    def lookup(self, namespace: str, key: str, fallback_key: str | None = None) -> Any | None:
        self._ensure_loaded()
        bucket = self._data.get(namespace, {})
        if key in bucket:
            return bucket[key]
        if fallback_key and fallback_key in bucket:
            logger.info(
                "cassette: %s exact-key miss, fallback hit (key=%s)", namespace, fallback_key
            )
            return bucket[fallback_key]
        logger.warning("cassette: %s MISS (key=%s) — no recorded fixture", namespace, key)
        return None

    def record(self, namespace: str, key: str, value: Any) -> None:
        self._ensure_loaded()
        with self._lock:
            self._data.setdefault(namespace, {})[key] = value

    def save(self) -> None:
        self._ensure_loaded()
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(self._data, indent=2, sort_keys=True, default=str))
        logger.info("cassette: saved %d namespace(s) to %s", len(self._data), self._path)


_cassette: Cassette | None = None


def get_cassette() -> Cassette:
    """Module-level singleton, path resolved from settings on first use."""
    global _cassette
    if _cassette is None:
        from backend.app.config import settings

        _cassette = Cassette(settings.DEMO_CASSETTE_PATH)
    return _cassette
