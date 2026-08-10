import { Card } from "./ui/Card";
import { Badge } from "./ui/Badge";

// The visible evidence of the whole booking architecture: every confirmed
// reservation carries a provider-issued confirmation_id (the field the
// no-hallucinated-booking guardrail keys on — see
// backend/app/orchestrator/nodes/confirmation.py), foregrounded here in
// mono type rather than buried in prose.
export function ReservationCard({ confirmations, calendarIcs }) {
  const hasConfirmations = confirmations && confirmations.length > 0;
  if (!hasConfirmations && !calendarIcs) return null;

  return (
    <Card className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold text-ink">Reservations</h3>
      {confirmations?.map((c, i) => (
        <div key={i} className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <span className="text-ink-dim">
            <Badge variant="success">confirmed</Badge> {c.booking_type} — {c.description}
          </span>
          <code className="rounded bg-border/50 px-1.5 py-0.5 font-mono text-xs text-ink">
            {c.confirmation_id}
          </code>
        </div>
      ))}
      {calendarIcs && <p className="text-xs text-ink-faint">📅 Calendar hold created for this trip.</p>}
    </Card>
  );
}
