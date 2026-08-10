"""Recording helpers — used at each seam when DEMO_RECORD=true.

A seam calls record() with its own real (live) result right after making
the real call, so the cassette accumulates real responses over the course
of a normal run. Nothing here touches the network itself; that's still the
seam's own live code path — record() only persists what came back.
"""

from typing import Any

from backend.app.demo.cassette import get_cassette


def record(namespace: str, key: str, value: Any) -> None:
    get_cassette().record(namespace, key, value)


def save() -> None:
    """Flush the cassette to disk. Call once at the end of a capture run —
    see scripts/capture_demo_fixture.py."""
    get_cassette().save()
