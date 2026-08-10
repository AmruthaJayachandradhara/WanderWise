import { buildDays } from "../lib/itinerary";
import { Card } from "./ui/Card";
import { Badge } from "./ui/Badge";

function formatTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  } catch {
    return iso;
  }
}

function formatDate(iso) {
  try {
    return new Date(`${iso}T00:00:00`).toLocaleDateString([], {
      weekday: "short",
      month: "short",
      day: "numeric",
    });
  } catch {
    return iso;
  }
}

export function ItineraryCard({ weather, selectedFlight, selectedHotel, selectedRestaurant, events }) {
  const days = buildDays({ weather, selectedFlight, selectedHotel, selectedRestaurant, events });
  if (days.length === 0) return null;

  return (
    <Card className="flex flex-col gap-3">
      <h3 className="text-sm font-semibold text-ink">Day-by-day itinerary</h3>
      <ol className="flex flex-col gap-3">
        {days.map((day) => (
          <li key={day.date} className="border-t border-border pt-3 first:border-t-0 first:pt-0">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-sm font-medium text-ink">
                Day {day.dayNumber} · {formatDate(day.date)}
              </span>
              {day.weather && (
                <span className="text-xs text-ink-dim">
                  {day.weather.description} · {Math.round(day.weather.high)}° / {Math.round(day.weather.low)}°
                </span>
              )}
            </div>
            <ul className="mt-1.5 flex flex-col gap-1 text-sm text-ink-dim">
              {day.flight && (
                <li>
                  ✈ {day.flight.carrier} — {formatTime(day.flight.departure_at)} →{" "}
                  {formatTime(day.flight.arrival_at)} ({day.flight.stops ?? 0} stop
                  {day.flight.stops === 1 ? "" : "s"})
                </li>
              )}
              {day.hotel && <li>🏨 {day.hotel.name}</li>}
              {day.restaurant && (
                <li>
                  🍽 {day.restaurant.name} · {formatTime(day.restaurant.slot)}, party of{" "}
                  {day.restaurant.party_size ?? 2}
                </li>
              )}
              {day.events.map((event, i) => (
                <li key={i} className="flex items-center gap-1.5">
                  🎫 {event.name}
                  <Badge variant="neutral">deep link — not booked in-app</Badge>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </Card>
  );
}
