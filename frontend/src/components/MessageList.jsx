import { ActionDraft } from "./ActionDraft";
import { BudgetBar } from "./BudgetBar";
import { Citations } from "./Citations";
import { DegradedNotice } from "./DegradedNotice";
import { ItineraryCard } from "./ItineraryCard";
import { ProgressTrail } from "./ProgressTrail";
import { ReservationCard } from "./ReservationCard";
import { Badge } from "./ui/Badge";

function MessageBubble({ message, onRespondToConfirmation }) {
  const { role, text, progress, interrupt, meta, error } = message;
  const isUser = role === "user";
  const isStreamingText = progress && progress.length > 0;

  return (
    <div
      className={`flex max-w-[42rem] flex-col gap-2 rounded-card border px-4 py-3 ${
        isUser ? "self-end border-accent/30 bg-accent-soft" : "self-start border-border bg-surface"
      }`}
    >
      <span className="text-xs font-medium uppercase tracking-wide text-ink-faint">
        {isUser ? "You" : "WanderWise"}
      </span>

      {isStreamingText && <ProgressTrail nodes={progress} />}

      {!isStreamingText && text && !error && (
        <p className="whitespace-pre-wrap text-sm text-ink">{text}</p>
      )}

      {error && <DegradedNotice>{text}</DegradedNotice>}

      {interrupt && (
        <ActionDraft
          pendingActions={interrupt.pendingActions}
          emailDraft={interrupt.emailDraft}
          onRespond={onRespondToConfirmation}
        />
      )}

      {meta && (
        <div className="flex flex-col gap-2">
          <ReservationCard confirmations={meta.confirmations} calendarIcs={meta.calendarIcs} />
          <Citations visaAnswer={meta.visaAnswer} citations={meta.citations} ragStale={meta.ragStale} />
          <ItineraryCard
            weather={meta.weather}
            selectedFlight={meta.selectedFlight}
            selectedHotel={meta.selectedHotel}
            selectedRestaurant={meta.selectedRestaurant}
            events={meta.events}
          />
          <BudgetBar budget={meta.budgetBreakdown} />

          {meta.degradedFlags?.length > 0 && (
            <DegradedNotice>
              Some data was unavailable and this answer used a fallback: {meta.degradedFlags.join(", ")}.
            </DegradedNotice>
          )}

          <div className="flex flex-wrap items-center gap-1.5 pt-1 text-xs text-ink-faint">
            {meta.location && <span>📍 {meta.location}</span>}
            {meta.routerTier && <Badge>router: {meta.routerTier}</Badge>}
            {meta.assembleTier && <Badge>assemble: {meta.assembleTier}</Badge>}
            {meta.demoMode && <Badge variant="accent">demo mode — replayed, not live</Badge>}
            {meta.degraded && <Badge variant="warn">degraded</Badge>}
          </div>
        </div>
      )}
    </div>
  );
}

export function MessageList({ messages, onRespondToConfirmation }) {
  return (
    <div className="flex flex-col gap-4">
      {messages.map((msg, i) => (
        <MessageBubble key={i} message={msg} onRespondToConfirmation={onRespondToConfirmation} />
      ))}
    </div>
  );
}
