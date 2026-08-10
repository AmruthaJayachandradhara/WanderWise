import { useEffect, useRef } from "react";
import { useStream } from "../hooks/useStream";
import { ChatInput } from "./ChatInput";
import { MessageList } from "./MessageList";

export function Chat() {
  const { messages, status, sendQuery, respondToConfirmation, cancel } = useStream();
  const isStreaming = status === "streaming";
  const isAwaitingConfirmation = status === "awaiting_confirmation";
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  useEffect(() => cancel, [cancel]);

  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col gap-4 px-4 py-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold text-ink">WanderWise</h1>
        <p className="text-sm text-ink-dim">
          AI travel planning with real booking, calendar holds &amp; drafted email.
        </p>
      </header>

      <main className="flex flex-1 flex-col gap-4 overflow-y-auto pb-2">
        <MessageList messages={messages} onRespondToConfirmation={respondToConfirmation} />
        <div ref={bottomRef} />
      </main>

      <footer className="flex flex-col gap-2 border-t border-border pt-4">
        <ChatInput onSend={sendQuery} disabled={isStreaming || isAwaitingConfirmation} />
        {isStreaming && (
          <div className="flex items-center gap-2 text-sm text-ink-faint">
            <span aria-live="polite">Thinking…</span>
            <button type="button" onClick={cancel} className="text-accent underline underline-offset-2">
              Cancel
            </button>
          </div>
        )}
        {isAwaitingConfirmation && (
          <p className="text-sm text-ink-dim" aria-live="polite">
            Waiting for your confirmation above…
          </p>
        )}
      </footer>
    </div>
  );
}
