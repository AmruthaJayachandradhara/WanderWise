// Maps LangGraph node names (backend/app/orchestrator/graph.py) to
// human-readable progress copy, so the multi-agent run reads as a story
// instead of "Processing: memory → input_guardrail → …".
const LABELS = {
  memory: "Loading your profile…",
  input_guardrail: "Checking your request…",
  refusal: "Request blocked",
  cache_lookup: "Checking cache…",
  router: "Routing your request…",
  decompose: "Breaking down your query…",
  plan: "Planning which agents to dispatch…",
  travel_search: "Searching flights & hotels…",
  weather: "Checking the forecast…",
  rag: "Checking visa requirements…",
  activities: "Finding restaurants & events…",
  budget: "Reasoning about your budget…",
  action: "Drafting your itinerary email…",
  confirmation_gate: "Waiting for your confirmation…",
  booking_execution: "Booking your reservations…",
  assemble: "Assembling your itinerary…",
  output_guardrail: "Reviewing the answer…",
  reflection: "Double-checking the answer…",
  session_update: "Wrapping up…",
};

export function nodeLabel(node) {
  return LABELS[node] || node;
}
