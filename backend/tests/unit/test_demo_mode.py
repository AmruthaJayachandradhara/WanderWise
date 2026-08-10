"""Unit tests for demo mode (Phase 6) — the cassette layer, the fixture
booking provider, and the "zero live external calls" guarantee.

No network, no LLM (except the last test, which proves the graph never
attempts either while DEMO_MODE=true — that's the whole point of it).
"""

import json

import httpx
from langgraph.types import Command

from backend.app.booking.fixture_provider import FixtureBookingProvider
from backend.app.booking.provider import (
    BookingProvider,
    Confirmation,
    Reservation,
    ReservationRequest,
)
from backend.app.config import settings
from backend.app.demo.cassette import Cassette, make_key


# ---------------------------------------------------------------------------
# Cassette
# ---------------------------------------------------------------------------

def test_make_key_stable_and_order_independent():
    a = make_key({"query": "visa", "country_iso": "JP"})
    b = make_key({"country_iso": "JP", "query": "visa"})
    assert a == b
    assert a == make_key({"query": "visa", "country_iso": "JP"})


def test_make_key_distinguishes_different_payloads():
    assert make_key({"a": 1}) != make_key({"a": 2})


def test_cassette_exact_key_hit(tmp_path):
    path = tmp_path / "cassette.json"
    c = Cassette(str(path))
    c.record("llm", "k1", {"text": "hello"})
    assert c.lookup("llm", "k1") == {"text": "hello"}


def test_cassette_fallback_key_used_on_exact_miss(tmp_path):
    path = tmp_path / "cassette.json"
    c = Cassette(str(path))
    c.record("llm", "fallback-key", {"text": "close enough"})
    assert c.lookup("llm", "exact-key-not-present", fallback_key="fallback-key") == {
        "text": "close enough"
    }


def test_cassette_miss_returns_none(tmp_path):
    path = tmp_path / "cassette.json"
    c = Cassette(str(path))
    assert c.lookup("llm", "nope") is None
    assert c.lookup("llm", "nope", fallback_key="also-nope") is None


def test_cassette_missing_file_loads_empty_not_raise(tmp_path):
    path = tmp_path / "does_not_exist.json"
    c = Cassette(str(path))
    assert c.lookup("tool:WeatherTool", "anything") is None


def test_cassette_save_and_reload_round_trip(tmp_path):
    path = tmp_path / "cassette.json"
    c1 = Cassette(str(path))
    c1.record("rag_retrieve", "k1", [{"text": "chunk one"}])
    c1.save()

    c2 = Cassette(str(path))
    assert c2.lookup("rag_retrieve", "k1") == [{"text": "chunk one"}]
    raw = json.loads(path.read_text())
    assert raw["rag_retrieve"]["k1"] == [{"text": "chunk one"}]


# ---------------------------------------------------------------------------
# Fixture booking provider
# ---------------------------------------------------------------------------

def test_fixture_provider_satisfies_booking_provider_protocol():
    provider = FixtureBookingProvider()
    assert isinstance(provider, BookingProvider)


def test_fixture_provider_reserve_confirm_flight_from_seed():
    provider = FixtureBookingProvider()
    req = ReservationRequest(
        booking_type="flight", offer_id="off_anything", idempotency_key="k",
    )
    reserved = provider.reserve(req)
    assert reserved.success
    assert isinstance(reserved.data, Reservation)
    assert reserved.data.status == "confirmed"

    confirmed = provider.confirm(reserved.data.reservation_id)
    assert confirmed.success
    assert isinstance(confirmed.data, Confirmation)
    assert confirmed.data.confirmation_id  # non-empty


def test_fixture_provider_reserve_confirm_restaurant_from_seed():
    provider = FixtureBookingProvider()
    req = ReservationRequest(
        booking_type="restaurant", offer_id="venue_anything", idempotency_key="k",
    )
    reserved = provider.reserve(req)
    assert reserved.success
    confirmed = provider.confirm(reserved.data.reservation_id)
    assert confirmed.success


def test_fixture_provider_unknown_booking_type_degrades_not_raises():
    provider = FixtureBookingProvider()
    req = ReservationRequest(booking_type="cruise", offer_id="x", idempotency_key="k")
    result = provider.reserve(req)
    assert result.success is False
    assert result.degraded is True


def test_fixture_provider_confirm_unknown_reservation_degrades():
    provider = FixtureBookingProvider()
    result = provider.confirm("not-a-real-reservation-id")
    assert result.success is False
    assert result.degraded is True


# ---------------------------------------------------------------------------
# get_provider() routes to fixture in demo mode
# ---------------------------------------------------------------------------

def test_get_provider_routes_to_fixture_in_demo_mode(monkeypatch):
    from backend.app.booking import provider as provider_module

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "DEMO_RECORD", False)
    provider_module._instances.clear()
    try:
        p = provider_module.get_provider("flight")
        assert p.provider_name == "fixture"
    finally:
        provider_module._instances.clear()


# ---------------------------------------------------------------------------
# The teeth of it: a full graph run under DEMO_MODE with the network cut off
# ---------------------------------------------------------------------------

def _raise_on_network(*args, **kwargs):
    raise AssertionError(
        "demo mode made a live network call — this is exactly what DEMO_MODE "
        "exists to prevent (Gemini 1,500 RPD limit / Duffel sandbox flakiness)"
    )


async def _raise_on_network_async(*args, **kwargs):
    raise AssertionError(
        "demo mode made a live async network call — this is exactly what "
        "DEMO_MODE exists to prevent"
    )


def test_full_graph_run_makes_zero_network_calls_in_demo_mode(monkeypatch):
    """Runs the real headline-narrative query through the compiled graph
    with DEMO_MODE=true and httpx patched to raise on any request. Every
    node executes for real (guardrails, routing, decomposition, the four
    parallel agents, budget, action, the confirmation-gate interrupt,
    booking execution, assemble, output guardrail) — only the five
    external seams are cassette-backed. Proves zero network rather than
    asserting it: even with no cassette captured yet in this environment
    (cache misses everywhere), the run must complete without ever hitting
    httpx, because every seam's fallback on a cassette miss is a degraded
    result, never a live call.
    """
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "DEMO_RECORD", False)
    monkeypatch.setattr(settings, "UPSTASH_REDIS_URL", "")  # force in-memory cache backend

    monkeypatch.setattr(httpx.Client, "request", _raise_on_network)
    monkeypatch.setattr(httpx.AsyncClient, "request", _raise_on_network_async)
    monkeypatch.setattr(httpx, "get", _raise_on_network)
    monkeypatch.setattr(httpx, "post", _raise_on_network)

    from backend.app.booking import provider as provider_module
    provider_module._instances.clear()

    from backend.app.orchestrator.graph import graph

    query = (
        "Plan a Japan trip for me and my partner — I have a US passport, she "
        "has an Indian passport. Book us a flight and hotel to Tokyo, a "
        "dinner reservation, and tell us if we need visas. Budget $5000."
    )
    config = {"configurable": {"thread_id": "test-demo-mode-zero-network"}}

    first = graph.invoke({"user_id": "demo-user", "query": query}, config=config)

    assert "__interrupt__" in first, (
        "expected the run to pause at the confirmation gate — action_node "
        "always queues an email_send action, so pending_actions is never empty"
    )

    result = graph.invoke(Command(resume={"approved": True}), config=config)

    assert result.get("summary")
    assert result.get("email_status") in {"approved", "drafted", "discarded"}

    provider_module._instances.clear()


def test_declined_control_path_also_makes_zero_network_calls(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "DEMO_RECORD", False)
    monkeypatch.setattr(settings, "UPSTASH_REDIS_URL", "")

    monkeypatch.setattr(httpx.Client, "request", _raise_on_network)
    monkeypatch.setattr(httpx.AsyncClient, "request", _raise_on_network_async)
    monkeypatch.setattr(httpx, "get", _raise_on_network)
    monkeypatch.setattr(httpx, "post", _raise_on_network)

    from backend.app.booking import provider as provider_module
    provider_module._instances.clear()

    from backend.app.orchestrator.graph import graph

    # Same headline query as the approved-path test above: under full
    # cassette-miss degradation (every LLM call returns a degraded stub),
    # a vaguer query can fail the input guardrail before ever reaching
    # action_node. The explicit "book us a flight and hotel..." phrasing
    # is what reliably sets booking_requested and reaches the gate.
    query = (
        "Plan a Japan trip for me and my partner — I have a US passport, she "
        "has an Indian passport. Book us a flight and hotel to Tokyo, a "
        "dinner reservation, and tell us if we need visas. Budget $5000."
    )
    config = {"configurable": {"thread_id": "test-demo-mode-declined"}}
    first = graph.invoke({"user_id": "demo-user", "query": query}, config=config)
    assert "__interrupt__" in first

    result = graph.invoke(Command(resume={"approved": False}), config=config)
    assert result.get("email_status") == "discarded"
    assert not result.get("confirmations")

    provider_module._instances.clear()
