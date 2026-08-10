"""Capture the headline demo narrative into the DEMO_MODE cassette.

⚠ Requires live credentials with headroom: GEMINI_API_KEY (the Gemini free
tier is 1,500 requests/day), DUFFEL_API_KEY (sandbox), QDRANT_URL. This is
the one Phase 6 step that must be run by a human against real services —
nothing about DEMO_MODE itself needs live calls once this has been run.

Runs the two-call confirmation-gate cycle (the same recipe documented in
data/fixtures/README.md's "Phase 4 — full multi-passport narrative"
section): an initial invoke that pauses at the confirmation gate, then a
resumed invoke with the user's decision. DEMO_RECORD=true makes every
seam (tools, LLM, RAG retrieval, booking, FX) persist its real response
into the cassette as the graph runs for real.

Usage:
  uv run python scripts/capture_demo_fixture.py
  uv run python scripts/capture_demo_fixture.py --decline

Then verify zero network egress on replay:
  DEMO_MODE=true uv run pytest backend/tests/unit/test_demo_mode.py -k zero_network -v
"""

import argparse
import logging
import os
import sys

sys.path.insert(0, ".")

# DEMO_RECORD must be set before backend.app.config is imported anywhere,
# since llm.py builds its module-level singleton (`llm = LLMClient()`) at
# import time and every seam reads settings.DEMO_RECORD lazily per call —
# but settings itself is a module-level singleton too, so flipping the env
# var after import wouldn't be picked up without a fresh Settings() build.
os.environ["DEMO_RECORD"] = "true"
os.environ.setdefault("DEMO_MODE", "false")

from backend.app.config import settings  # noqa: E402
from backend.app.demo.record import save  # noqa: E402
from backend.app.logging_config import setup_logging  # noqa: E402

setup_logging("INFO")
logger = logging.getLogger(__name__)

_QUERY = (
    "Plan a Japan trip for me and my partner — I have a US passport, she has "
    "an Indian passport. Book us a flight and hotel to Tokyo, a dinner "
    "reservation, and tell us if we need visas. Budget $5000."
)


def _require_credentials() -> None:
    missing = [
        name for name in ("GEMINI_API_KEY", "DUFFEL_API_KEY", "QDRANT_URL")
        if not os.environ.get(name)
    ]
    if missing:
        logger.error(
            "Missing live credentials for capture: %s. This script calls real "
            "Gemini + Duffel sandbox + Qdrant — see the module docstring.",
            ", ".join(missing),
        )
        sys.exit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decline", action="store_true",
        help="Capture the declined-control path (email discarded, no bookings) "
             "instead of the approved headline narrative.",
    )
    parser.add_argument(
        "--thread-id", default=None,
        help="Override the checkpoint thread_id (default: derived from --decline).",
    )
    args = parser.parse_args()

    _require_credentials()

    assert settings.DEMO_RECORD, "DEMO_RECORD must be true — see top of this script"
    assert not settings.DEMO_MODE, "DEMO_MODE must be false during capture (need real calls)"

    # Imported after the env vars above so the compiled graph and its node
    # modules see DEMO_RECORD=true from the start.
    from langgraph.types import Command

    from backend.app.orchestrator.graph import graph

    thread_id = args.thread_id or (
        "capture-japan-two-passports-declined" if args.decline
        else "capture-japan-two-passports-approved"
    )
    config = {"configurable": {"thread_id": thread_id}}

    logger.info("Capture: invoking graph (thread_id=%s)", thread_id)
    first = graph.invoke({"user_id": "demo-user", "query": _QUERY}, config=config)

    if "__interrupt__" not in first:
        logger.error(
            "Expected the run to pause at the confirmation gate — got a "
            "completed result instead. Nothing pending to approve/decline "
            "means this query didn't trigger booking_requested; check "
            "decompose_node or the query text above."
        )
        return 1

    approved = not args.decline
    logger.info("Capture: resuming thread %s (approved=%s)", thread_id, approved)
    result = graph.invoke(Command(resume={"approved": approved}), config=config)

    save()

    logger.info(
        "Capture complete — cassette written to %s. Summary (%d chars): %s",
        settings.DEMO_CASSETTE_PATH,
        len(result.get("summary", "")),
        (result.get("summary") or "")[:200],
    )
    logger.info(
        "Next: verify zero live calls on replay — "
        "DEMO_MODE=true uv run pytest backend/tests/unit/test_demo_mode.py -k zero_network -v"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
