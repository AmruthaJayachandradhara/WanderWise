/**
 * Sends a chat query and returns an EventSource-like async iterator
 * that yields parsed SSE events from the backend.
 *
 * Each yielded value is { event, data } where data is already JSON-parsed.
 * threadId is sent through so a query continues the same LangGraph
 * checkpoint (session memory) instead of starting a fresh thread every turn.
 */
export async function* streamChat(query, userId = null, threadId = null, signal) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, user_id: userId, thread_id: threadId }),
    signal,
  });
  yield* parseSSE(response);
}

/**
 * Resumes a run paused at the confirmation gate (Phase 4 human-in-the-loop
 * booking/email gate) with the user's approve/decline decision. Streams the
 * remaining progress/done events the same way streamChat does.
 */
export async function* resumeChat(threadId, approved, signal) {
  const response = await fetch("/api/chat/resume", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, approved }),
    signal,
  });
  yield* parseSSE(response);
}

/**
 * Spec-correct SSE parsing: an event ends at a blank line, and can carry
 * multiple `data:` lines (joined with \n) preceded by one `event:` line.
 * Comment lines (sse_starlette's `:` keep-alive pings) and any other field
 * are silently ignored rather than mis-parsed as data.
 */
async function* parseSSE(response) {
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${response.statusText}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let currentEvent = "message";
  let dataLines = [];

  function* flush() {
    if (dataLines.length === 0) return;
    const raw = dataLines.join("\n");
    dataLines = [];
    try {
      yield { event: currentEvent, data: JSON.parse(raw) };
    } catch {
      yield { event: currentEvent, data: raw };
    }
    currentEvent = "message";
  }

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // keep incomplete last line

    for (const line of lines) {
      if (line === "") {
        yield* flush();
      } else if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
      // any other field (id:, retry:) or a ":" comment line is ignored
    }
  }
  yield* flush();
}
