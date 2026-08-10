// Composes a client-side day-by-day itinerary from the pieces the backend
// already emits (weather.daily, selected_flight, selected_hotel,
// selected_restaurant, events) — no backend reasoning added. There's no
// structured itinerary in GraphState (assemble_node returns one free-text
// summary string), so this is the only real logic in the frontend, kept
// pure and unit-testable on purpose.
//
// The hotel offer carries no check-in/check-out dates (HotelOffer has no
// date fields — see backend/app/tools/duffel.py), so it's shown spanning
// every day in the forecast window, which is the closest honest proxy for
// "the length of the trip" available on the client.
export function buildDays({ weather, selectedFlight, selectedHotel, selectedRestaurant, events }) {
  const daily = weather?.daily ?? [];
  if (daily.length === 0) return [];

  const flightDate = selectedFlight?.departure_at?.slice(0, 10) ?? null;
  const restaurantDate = selectedRestaurant?.slot?.slice(0, 10) ?? null;

  const eventsByDate = new Map();
  for (const event of events ?? []) {
    if (!event.date) continue;
    if (!eventsByDate.has(event.date)) eventsByDate.set(event.date, []);
    eventsByDate.get(event.date).push(event);
  }

  return daily.map((day, i) => ({
    date: day.date,
    dayNumber: i + 1,
    weather: {
      high: day.max_temp_c,
      low: day.min_temp_c,
      precipitationMm: day.precipitation_mm,
      description: day.description,
    },
    flight: day.date === flightDate ? selectedFlight : null,
    hotel: selectedHotel ?? null,
    restaurant: day.date === restaurantDate ? selectedRestaurant : null,
    events: eventsByDate.get(day.date) ?? [],
  }));
}
