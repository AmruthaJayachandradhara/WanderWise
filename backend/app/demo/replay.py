"""Replay helper — used at each seam when DEMO_MODE=true.

A cassette miss returns None here; every seam that calls replay() is
responsible for turning that into its own already-established degraded
result (BaseTool.run degrades to ToolResult(success=False, degraded=True),
retrieve() degrades to [], etc.) rather than raising — demo mode must never
be less graceful than live mode.
"""

from typing import Any

from backend.app.demo.cassette import get_cassette


def replay(namespace: str, key: str, fallback_key: str | None = None) -> Any | None:
    return get_cassette().lookup(namespace, key, fallback_key)
