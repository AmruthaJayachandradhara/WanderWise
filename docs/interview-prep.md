# Interview prep — narratives mapped to JD asks

Each story below maps a system component to something these roles
(AI Engineer / Forward Deployed Engineer) actually probe for. Every claim
is backed by something you can show live: code, a trace, a dashboard, or a
passing/failing CI gate — walk **diagram → code → trace → dashboard** on
request (`docs/architecture.mmd` is the anchor).

---

## Orchestration

**The ask:** "Tell me about an agentic system you've built" / "How do you
decide what's an LLM call vs. a tool call vs. deterministic code?"

**The story:** "RAG is one tool among several the orchestrator can reach
for — the agent decides when to retrieve, call an API, compute, remember,
or act." Point at the architecture diagram: `plan` fans out to four
independent agents (travel search, weather, RAG, activities) in parallel,
not sequentially, and RAG sits at the same rank as the other three — it's
not the spine of the system, it's one branch. The graph itself enforces
structure a single prompt can't: guardrails, the budget check, and the
confirmation gate are **graph edges**, not things the model is asked
nicely to do.

**Where it lives:** `backend/app/orchestrator/graph.py` (the compiled
topology), `backend/app/orchestrator/nodes/plan.py` (the fan-out).

---

## Cost / latency

**The ask:** "How do you control LLM cost at scale?" / "How do you think
about latency in a multi-step agent?"

**The story:** Every LLM call passes a **tier** (`small` / `large`), never
a model name — `LLMClient.complete(tier, messages)`. Cheap Flash-Lite
handles classification, extraction, and routing; the expensive Flash tier
is reserved for the one step where token quality visibly matters —
assembling the final itinerary. That split is most of the cost story, and
it's visible per-run in the message footer (`router: small`,
`assemble: large`) and aggregated in the LangSmith cost-by-tier dashboard.
Latency: the four independent agents run in parallel (LangGraph fan-out),
and SSE streams node-level progress so a multi-second run feels alive
instead of frozen.

**Where it lives:** `backend/app/llm/client.py`, `scripts/run_dashboards.py`.

---

## Reliability

**The ask:** "Tell me about a time an LLM gave a wrong or hallucinated
answer — how would you catch that in production?"

**The story:** Induce it live. `data/fixtures/hallucination_japan_visa.json`
has a retrieved source stating 90 visa-free days and a model answer
claiming 60. The output grounding guardrail scores the answer against its
retrieved sources; a 60-day claim against a 90-day source fails grounding
and routes to `reflection`, which critiques and regenerates — the
corrected, cited 90-day answer is what actually reaches the user. This is
a loop in the compiled graph (`output_guardrail ⟷ reflection`, capped at 2
attempts), not a manual fix. Separately: infra-level retry (exponential
backoff → tier demotion → Groq fallback → degraded stub) handles "the API
is down," which is a different failure mode from "the API answered but was
wrong" — the two are deliberately separate mechanisms.

**Where it lives:** `backend/app/guardrails/output.py`,
`backend/app/orchestrator/nodes/reflection.py`,
`backend/app/reliability/{retry,fallback,circuit}.py`.

---

## Trustworthiness

**The ask:** "How do you prevent regressions when prompts change?" /
"How do you make an agent's output trustworthy?"

**The story — prompt drift / eval rigor (the direct answer to "how do you
handle prompt drift or LLM regression"):** "Every prompt is a versioned
artifact with its own eval cases; CI gates each prompt independently
before running the full graph; traces record `prompt_id` + `version`, so a
regression is attributable to a specific prompt at a specific version, not
a vague 'the AI got worse.'" 17 prompts, each a YAML with `version`,
`changelog`, and a mirrored eval dataset (`backend/tests/eval/cases/`).
`.github/workflows/ci.yml` runs a 5-prompt slice plus the 23-case graph
suite on every push; a failing threshold blocks the deploy job.

**The staleness half:** RAG answers carry `last_verified` per source; when
any retrieved chunk exceeds its collection's staleness threshold (2 days
for advisories, 14 for visa/entry, 60 for destination guides), the answer
is flagged with a "verify before travel" warning — visible in the
Citations component, not buried in a log.

**Where it lives:** `backend/app/prompts/library/`,
`backend/tests/eval/run_prompt_eval.py`, `backend/app/rag/staleness.py`.

---

## FDE-specific

**The ask:** "What happens when a partner API you integrate with is down
or doesn't exist yet?" / "How do you deploy something that survives a
messy real environment?"

**The story — the principled call where no API exists:** there's no public
restaurant-reservation API suitable for a portfolio project (OpenTable's
is partner-gated). Rather than fake it with a hardcoded response, built a
**self-hosted reservation microservice** with real partner-API semantics —
idempotent reserve (`Idempotency-Key` header), a `409` on slot conflict,
confirm-mints-a-real-ID, cancel/rollback — behind the exact same
`BookingProvider` contract Duffel implements for real flight bookings.
Swapping in a real OpenTable/Resy integration later is a config change
(`BOOKING_PROVIDER_MAP`), not a rewrite. The same interface runs mounted
in-process (HF Spaces), standalone (docker-compose microservices profile),
or fully networked — same code, three topologies.

**Graceful degradation everywhere:** every tool has a declared failure
mode — a down Duffel sandbox, an unreachable Overpass instance, or a
Gemini quota exhaustion all degrade to a typed, honest partial result
(`ToolResult(degraded=True)`), never a hung request or a raw stack trace.
The frontend surfaces this directly: "couldn't reach live hotel inventory,
showing cached options" reads as production maturity, not failure.

**Live fault-tolerant deployment:** single Docker container on Hugging
Face Spaces, CI-gated on both the backend eval suite and a frontend
build/lint/test job before deploy, with a `DEMO_MODE` fallback (record/
replay cassette at all five external seams) that makes a live walkthrough
immune to rate limits or sandbox flakiness — the same reliability story
applied to the demo itself.

**Where it lives:** `backend/app/reservation_service/`,
`backend/app/booking/provider.py`, `backend/app/tools/base.py`,
`backend/app/demo/`.

---

## Resume line

> Built a production-shaped agentic AI travel planner: a LangGraph
> orchestrator with **2-tier LLM routing** (Gemini 2.5 Flash-Lite + Flash
> via Google AI Studio free tier), **input/output guardrails**, **infra +
> self-reflection retry logic**, an **advanced RAG** subsystem (hybrid
> retrieval, query decomposition, staleness-triggered auto re-ingestion),
> **short/long-term memory + semantic caching**, **real flight booking via
> Duffel**, and a **provider-agnostic booking abstraction** (real API +
> self-built reservation microservice) — with always-on tracing, a
> CI-gated eval suite, and a cloud-deployed live demo. Python/FastAPI +
> React; open-source stack (Gemini API, Qdrant, LangSmith, OpenStreetMap
> APIs).

Rehearse the reservation-service story above out loud — it's the answer to
"tell me about a time you had to build something because the right API
didn't exist," which is close to guaranteed in an FDE loop.
