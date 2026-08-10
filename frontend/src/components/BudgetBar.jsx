import { Card } from "./ui/Card";
import { Badge } from "./ui/Badge";

function formatMoney(amount, currency) {
  if (amount == null) return "—";
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${Math.round(amount)} ${currency}`;
  }
}

// Renders the Phase 2 budget reasoning (backend/app/orchestrator/nodes/budget.py)
// — a fixed 40/35/15/10 flights/lodging/activities/contingency split — not
// a new allocation computed on the client.
export function BudgetBar({ budget }) {
  if (!budget) return null;

  const {
    total_budget: totalBudget,
    currency,
    allocated,
    selected_flight_cost: flightCost,
    selected_hotel_cost: hotelCost,
    estimated_activities: activitiesCost,
    remaining,
    is_affordable: isAffordable,
  } = budget;

  const spent = (flightCost ?? 0) + (hotelCost ?? 0) + (activitiesCost ?? 0);
  const pct = totalBudget > 0 ? Math.min(100, Math.round((spent / totalBudget) * 100)) : 0;

  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-ink">Budget</h3>
        <Badge variant={isAffordable ? "success" : "warn"}>
          {isAffordable ? "Within budget" : "Over budget"}
        </Badge>
      </div>

      <div className="h-2.5 w-full overflow-hidden rounded-full bg-border">
        <div className="h-full bg-accent transition-[width]" style={{ width: `${pct}%` }} />
      </div>

      <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
        <div>
          <p className="text-xs text-ink-faint">Flights</p>
          <p className="text-ink">{formatMoney(flightCost, currency)}</p>
        </div>
        <div>
          <p className="text-xs text-ink-faint">Lodging</p>
          <p className="text-ink">{formatMoney(hotelCost, currency)}</p>
        </div>
        <div>
          <p className="text-xs text-ink-faint">Activities</p>
          <p className="text-ink">{formatMoney(activitiesCost, currency)}</p>
        </div>
        <div>
          <p className="text-xs text-ink-faint">Remaining</p>
          <p className="text-ink">{formatMoney(remaining, currency)}</p>
        </div>
      </div>

      <p className="text-xs text-ink-faint">
        Allocated: {formatMoney(allocated?.flights, currency)} flights ·{" "}
        {formatMoney(allocated?.lodging, currency)} lodging · {formatMoney(allocated?.activities, currency)}{" "}
        activities · {formatMoney(allocated?.contingency, currency)} contingency
      </p>
    </Card>
  );
}
