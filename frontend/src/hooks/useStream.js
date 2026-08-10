import { useCallback, useRef, useState } from "react";
import { streamChat, resumeChat } from "../api/chat";

/**
 * Manages a streaming chat session, including the Phase 4 confirmation gate:
 * a run can pause mid-stream awaiting the user's approve/decline decision
 * on high-risk actions (booking, sending the drafted email) before it
 * completes with the final itinerary.
 *
 * The thread_id is carried across turns (threadIdRef) so a query continues
 * the same LangGraph checkpoint — session memory (Phase 3) only engages
 * when turns share a thread, and every prior turn started a fresh one.
 *
 * Returns:
 *   messages              — array of { role, text, meta?, interrupt?, error? } objects
 *   status                — "idle" | "streaming" | "awaiting_confirmation" | "done" | "error"
 *   sendQuery              — function to start a new query
 *   respondToConfirmation — function(approved: bool) to resume a paused run
 *   cancel                 — aborts the in-flight stream, if any
 */
export function useStream() {
  const [messages, setMessages] = useState([]);
  const [status, setStatus] = useState("idle");
  const threadIdRef = useRef(null);
  const abortRef = useRef(null);

  const appendMessage = (msg) => setMessages((prev) => [...prev, msg]);

  const updateLast = (patch) =>
    setMessages((prev) => {
      const updated = [...prev];
      const last = { ...updated[updated.length - 1], ...patch };
      updated[updated.length - 1] = last;
      return updated;
    });

  const consumeStream = useCallback(async (iterator) => {
    for await (const { event, data } of iterator) {
      if (event === "progress") {
        setMessages((prev) => {
          const updated = [...prev];
          const last = { ...updated[updated.length - 1] };
          last.progress = [...(last.progress || []), data.node];
          updated[updated.length - 1] = last;
          return updated;
        });
      } else if (event === "interrupt") {
        threadIdRef.current = data.thread_id;
        updateLast({
          text: "",
          progress: undefined,
          interrupt: {
            threadId: data.thread_id,
            pendingActions: data.pending_actions || [],
            emailDraft: data.email_draft,
          },
        });
        setStatus("awaiting_confirmation");
        return;
      } else if (event === "done") {
        threadIdRef.current = data.thread_id;
        updateLast({
          text: data.summary || "(no summary)",
          progress: undefined,
          interrupt: undefined,
          meta: {
            location: data.location,
            routerTier: data.router_tier,
            assembleTier: data.assemble_tier,
            degraded: data.degraded,
            degradedFlags: data.degraded_flags || [],
            weather: data.weather,
            selectedFlight: data.selected_flight,
            selectedHotel: data.selected_hotel,
            selectedRestaurant: data.selected_restaurant,
            events: data.events,
            budgetBreakdown: data.budget_breakdown,
            visaAnswer: data.visa_answer,
            citations: data.citations || [],
            ragStale: data.rag_stale,
            confirmations: data.confirmations || [],
            calendarIcs: data.calendar_ics,
            emailDraft: data.email_draft,
            emailStatus: data.email_status,
            demoMode: data.demo_mode,
          },
        });
        setStatus("done");
      }
    }
  }, []);

  const sendQuery = useCallback(
    async (query) => {
      if (!query.trim()) return;

      appendMessage({ role: "user", text: query });
      setStatus("streaming");
      appendMessage({ role: "assistant", text: "", progress: [] });

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await consumeStream(streamChat(query, null, threadIdRef.current, controller.signal));
      } catch (err) {
        if (err.name === "AbortError") return;
        updateLast({ text: `Something went wrong: ${err.message}`, error: true });
        setStatus("error");
      }
    },
    [consumeStream]
  );

  const respondToConfirmation = useCallback(
    async (approved) => {
      const last = messages[messages.length - 1];
      const threadId = last?.interrupt?.threadId || threadIdRef.current;
      if (!threadId) return;

      updateLast({
        interrupt: undefined,
        progress: [],
        text: approved
          ? "Booking approved — finalising your itinerary…"
          : "Declined — wrapping up without booking…",
      });
      setStatus("streaming");

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await consumeStream(resumeChat(threadId, approved, controller.signal));
      } catch (err) {
        if (err.name === "AbortError") return;
        updateLast({ text: `Something went wrong: ${err.message}`, error: true });
        setStatus("error");
      }
    },
    [messages, consumeStream]
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  return { messages, status, sendQuery, respondToConfirmation, cancel };
}
