import { describe, expect, it } from "vitest";
import { buildDays } from "./itinerary";

const WEATHER = {
  daily: [
    { date: "2026-08-15", max_temp_c: 28, min_temp_c: 21, precipitation_mm: 0, description: "Clear sky" },
    { date: "2026-08-16", max_temp_c: 26, min_temp_c: 22, precipitation_mm: 4, description: "Light rain" },
    { date: "2026-08-17", max_temp_c: 29, min_temp_c: 23, precipitation_mm: 0, description: "Partly cloudy" },
  ],
};

const FLIGHT = {
  carrier: "Duffel Airways",
  departure_at: "2026-08-15T10:50:00",
  arrival_at: "2026-08-15T13:48:00",
  stops: 0,
};

const HOTEL = { name: "Shibuya Stay", total_price: 412, currency: "USD" };

const RESTAURANT = { name: "Ichiran Shibuya", slot: "2026-08-16T19:00", party_size: 2 };

const EVENTS = [{ name: "teamLab Planets", date: "2026-08-17" }];

describe("buildDays", () => {
  it("returns one day per weather.daily entry, in order", () => {
    const days = buildDays({ weather: WEATHER });
    expect(days).toHaveLength(3);
    expect(days.map((d) => d.date)).toEqual(["2026-08-15", "2026-08-16", "2026-08-17"]);
    expect(days.map((d) => d.dayNumber)).toEqual([1, 2, 3]);
  });

  it("returns [] when there is no weather forecast", () => {
    expect(buildDays({})).toEqual([]);
    expect(buildDays({ weather: null })).toEqual([]);
    expect(buildDays({ weather: { daily: [] } })).toEqual([]);
  });

  it("pins the flight to its departure date only", () => {
    const days = buildDays({ weather: WEATHER, selectedFlight: FLIGHT });
    expect(days[0].flight).toBe(FLIGHT);
    expect(days[1].flight).toBeNull();
    expect(days[2].flight).toBeNull();
  });

  it("spans the hotel across every day (no per-offer date range available)", () => {
    const days = buildDays({ weather: WEATHER, selectedHotel: HOTEL });
    expect(days.every((d) => d.hotel === HOTEL)).toBe(true);
  });

  it("pins the restaurant reservation to its slot date only", () => {
    const days = buildDays({ weather: WEATHER, selectedRestaurant: RESTAURANT });
    expect(days[0].restaurant).toBeNull();
    expect(days[1].restaurant).toBe(RESTAURANT);
    expect(days[2].restaurant).toBeNull();
  });

  it("groups events onto their matching date, empty array elsewhere", () => {
    const days = buildDays({ weather: WEATHER, events: EVENTS });
    expect(days[0].events).toEqual([]);
    expect(days[1].events).toEqual([]);
    expect(days[2].events).toEqual(EVENTS);
  });

  it("carries per-day weather fields through unchanged", () => {
    const days = buildDays({ weather: WEATHER });
    expect(days[1].weather).toEqual({
      high: 26,
      low: 22,
      precipitationMm: 4,
      description: "Light rain",
    });
  });
});
