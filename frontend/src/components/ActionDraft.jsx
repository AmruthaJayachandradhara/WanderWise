import { Card } from "./ui/Card";

// The UI for the Phase 4 confirmation gate: a graph edge, not a model
// decision (langgraph's interrupt() pauses the run at a checkpoint — see
// backend/app/orchestrator/nodes/confirmation.py). The high-risk path
// structurally cannot complete without this Confirm/Decline round trip.
export function ActionDraft({ pendingActions, emailDraft, onRespond }) {
  return (
    <Card className="flex flex-col gap-3 border-accent/40">
      <p className="text-sm font-semibold text-ink">Review before I proceed</p>

      {pendingActions?.length > 0 && (
        <ul className="flex flex-col gap-1 text-sm text-ink-dim">
          {pendingActions.map((action, i) => (
            <li key={i}>• {action.description || action.action_type}</li>
          ))}
        </ul>
      )}

      {emailDraft && (
        <div className="rounded-card border border-border bg-bg p-3 text-sm">
          <p className="font-medium text-ink">✉ {emailDraft.subject}</p>
          <p className="mt-1 whitespace-pre-wrap text-ink-dim">{emailDraft.body}</p>
        </div>
      )}

      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => onRespond(true)}
          className="rounded-card bg-accent px-3 py-1.5 text-sm font-medium text-accent-ink transition hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          Confirm
        </button>
        <button
          type="button"
          onClick={() => onRespond(false)}
          className="rounded-card border border-border px-3 py-1.5 text-sm font-medium text-ink-dim transition hover:bg-border/40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          Decline
        </button>
      </div>
    </Card>
  );
}
