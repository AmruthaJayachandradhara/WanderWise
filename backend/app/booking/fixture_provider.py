"""Fixture booking backend — demo mode's zero-network stand-in for Duffel/Mock.

Registered under BOOKING_PROVIDER_MAP as "fixture" and selected for every
booking type when DEMO_MODE=true (see provider.py's get_provider()).
reserve()/confirm() are the only methods the graph actually calls at
runtime (orchestrator/nodes/confirmation.py) — search(), check(), and
cancel() are unused today but implemented to satisfy the BookingProvider
protocol and to fail gracefully rather than raise if that ever changes.

Lookup order per call:
  1. The demo cassette's "booking" namespace — populated by wrapping the
     real Duffel/Mock provider in RecordingProvider during a DEMO_RECORD
     capture run (see backend/app/demo/provider_wrap.py). Exact match on
     the same (method, args) key the wrapper recorded.
  2. The static seed file (data/fixtures/booking_fixtures.json) — one
     canned reserve+confirm per booking type, good enough to make demo
     mode work before any capture has ever been run.
"""

import json
import logging
from pathlib import Path

from backend.app.booking.provider import (
    AvailabilityCheck,
    BookingSearchRequest,
    BookingSearchResult,
    Cancellation,
    Confirmation,
    Reservation,
    ReservationRequest,
)
from backend.app.demo.cassette import make_key
from backend.app.demo.replay import replay
from backend.app.tools.base import ToolResult

logger = logging.getLogger(__name__)

_SEED_PATH = Path("data/fixtures/booking_fixtures.json")
_seed: dict | None = None


def _load_seed() -> dict:
    global _seed
    if _seed is None:
        try:
            _seed = json.loads(_SEED_PATH.read_text())
        except Exception as exc:
            logger.warning("fixture_provider: seed file unavailable (%s)", exc)
            _seed = {}
    return _seed


class FixtureBookingProvider:
    provider_name = "fixture"
    booking_types = ("flight", "hotel", "restaurant")

    def search(self, req: BookingSearchRequest) -> ToolResult[BookingSearchResult]:
        # Unused at runtime — offer search happens via the dedicated tool
        # classes (DuffelFlightTool / DuffelStaysTool), themselves already
        # cassette-backed via BaseTool.run. Kept for protocol conformance.
        return ToolResult(success=True, data=BookingSearchResult(offers=[]))

    def check(self, offer_id: str) -> ToolResult[AvailabilityCheck]:
        return ToolResult(
            success=True,
            data=AvailabilityCheck(offer_id=offer_id, available=True, detail="demo mode"),
        )

    def reserve(self, req: ReservationRequest) -> ToolResult[Reservation]:
        key = make_key({
            "method": "reserve", "args": [req.model_dump(mode="json")], "kwargs": {},
        })
        raw = replay("booking", key)
        if raw is not None:
            return ToolResult(success=True, data=Reservation.model_validate(raw["data"]))

        entry = _load_seed().get(req.booking_type)
        if entry is None:
            return ToolResult(
                success=False, degraded=True,
                error=f"no demo fixture for booking_type={req.booking_type!r}",
            )
        return ToolResult(success=True, data=Reservation.model_validate(entry["reservation"]))

    def confirm(self, reservation_id: str) -> ToolResult[Confirmation]:
        key = make_key({"method": "confirm", "args": [reservation_id], "kwargs": {}})
        raw = replay("booking", key)
        if raw is not None:
            return ToolResult(success=True, data=Confirmation.model_validate(raw["data"]))

        for entry in _load_seed().values():
            if not isinstance(entry, dict):
                continue
            if entry.get("reservation", {}).get("reservation_id") == reservation_id:
                return ToolResult(success=True, data=Confirmation.model_validate(entry["confirmation"]))
        return ToolResult(
            success=False, degraded=True,
            error=f"no demo fixture for reservation_id={reservation_id!r}",
        )

    def cancel(self, reservation_id: str) -> ToolResult[Cancellation]:
        return ToolResult(
            success=True,
            data=Cancellation(reservation_id=reservation_id, status="cancelled", provider=self.provider_name),
        )


def get_provider() -> FixtureBookingProvider:
    return FixtureBookingProvider()
