"""Generic DEMO_RECORD wrapper for any BookingProvider.

Proxies a live Duffel/Mock provider so its real reserve()/confirm() results
get persisted into the cassette's "booking" namespace during a capture run
— without duplicating cassette logic inside each concrete provider (which
would mean touching five methods across two files). FixtureBookingProvider
(backend/app/booking/fixture_provider.py) reads back what this records.
"""

import logging
from typing import Any

from backend.app.demo.cassette import make_key
from backend.app.demo.record import record

logger = logging.getLogger(__name__)


def _to_jsonable(obj: Any) -> Any:
    return obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj


class RecordingProvider:
    """Wraps a BookingProvider, recording every call's result as it happens."""

    def __init__(self, inner) -> None:
        self._inner = inner
        self.provider_name = inner.provider_name
        self.booking_types = inner.booking_types

    def _record_call(self, method: str, *args, **kwargs):
        result = getattr(self._inner, method)(*args, **kwargs)
        key = make_key({
            "method": method,
            "args": [_to_jsonable(a) for a in args],
            "kwargs": {k: _to_jsonable(v) for k, v in kwargs.items()},
        })
        record("booking", key, result.model_dump(mode="json"))
        logger.info("demo record: booking.%s captured (key=%s)", method, key)
        return result

    def search(self, req):
        return self._record_call("search", req)

    def check(self, offer_id):
        return self._record_call("check", offer_id)

    def reserve(self, req):
        return self._record_call("reserve", req)

    def confirm(self, reservation_id):
        return self._record_call("confirm", reservation_id)

    def cancel(self, reservation_id):
        return self._record_call("cancel", reservation_id)
