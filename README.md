---
title: WanderWise
emoji: ✈️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# WanderWise — AI Travel Planning Agent

**A production-shaped agentic travel planner, not a RAG chatbot with a travel skin.** A LangGraph orchestrator decomposes a query, dispatches four agents in parallel (flights/hotels, weather, visa/advisory RAG, restaurants/events), reasons about budget, and takes real actions — flight booking, a restaurant reservation, a calendar hold, a gated email draft — behind a human-in-the-loop confirmation gate. RAG is one tool among several the orchestrator can reach for, not the whole system.

**Live demo:** https://gwuwanderwise-wanderwise.hf.space
**Recorded walkthrough:** _link pending — see [`docs/assets/README.md`](docs/assets/README.md)_
**Demo script:** [`docs/demo-script.md`](docs/demo-script.md) — a 5-minute, JD-aligned walkthrough of every capability below.

---

## Architecture

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "curve": "basis"}}}%%
flowchart TB
    FE["React frontend<br/>chat + itinerary UI"] -- "REST / SSE" --> API["FastAPI<br/>/api/chat · /api/chat/resume"]
    API --> IG

    subgraph ORCH["LangGraph orchestrator — plan · act · observe · reflect"]
        direction TB
        IG["input guardrails<br/>+ cache lookup"] --> ROUTE["router → decompose → plan"]
        ROUTE --> TS[travel_search]
        ROUTE --> WEA[weather]
        ROUTE --> RAG[rag]
        ROUTE --> ACT[activities]
        TS --> BUDGET[budget → action]
        WEA --> BUDGET
        RAG --> BUDGET
        ACT --> BUDGET
        BUDGET -- "pending actions" --> GATE{{"confirmation_gate<br/>interrupt() — human in the loop"}}
        GATE -- approved --> BOOK[booking_execution]
        GATE -- declined --> ASSEMBLE[assemble]
        BOOK --> ASSEMBLE
        BUDGET -- "nothing pending" --> ASSEMBLE
        ASSEMBLE --> OG["output guardrails<br/>⟷ self-reflection (≤2)"]
    end

    OG --> API

    TS -. search .-> DUFFEL[("Duffel API<br/>flights + Stays")]
    WEA -. forecast .-> METEO[("Open-Meteo")]
    RAG -. "hybrid retrieval" .-> QDRANT[("Qdrant + BM25<br/>visa · advisories · guides")]
    ACT -. search .-> PLACES[("OSM Overpass ·<br/>Ticketmaster")]
    BOOK == "BookingProvider seam" ==> DUFFEL
    BOOK == "BookingProvider seam" ==> RES[("Reservation service<br/>sandbox / mock")]
    BUDGET -. draft .-> CAL[("Calendar .ics ·<br/>email draft")]
    QDRANT --- INGEST["Ingestion +<br/>staleness re-ingestion"]

    CROSS["Cross-cutting: 2-tier LLM routing (Flash-Lite | Flash) · session + long-term memory + semantic cache · always-on LangSmith tracing · CI-gated eval suite"]
    ORCH -.- CROSS

    style RAG fill:#e7f2ee,stroke:#1f6f5c,color:#1b1b18
    style GATE fill:#fdf1de,stroke:#92500a,color:#1b1b18
    style CROSS fill:none,stroke:#9a9890,stroke-dasharray: 3 3,color:#6b6a63
```

A static render lives at [`docs/architecture.png`](docs/architecture.png); the source is [`docs/architecture.mmd`](docs/architecture.mmd).

---

## Dashboards

Generated via [`scripts/run_dashboards.py`](scripts/run_dashboards.py) against the LangSmith `wanderwise` project. Screenshots below are placeholders — see [`docs/assets/README.md`](docs/assets/README.md) for the exact capture steps.

<table>
<tr>
<td><img src="docs/assets/dashboard-latency.svg" width="320" alt="Latency p50/p95 dashboard panel"><br><sub>Latency (p50 / p95)</sub></td>
<td><img src="docs/assets/dashboard-cost-by-tier.svg" width="320" alt="Token cost by model tier dashboard panel"><br><sub>Token cost by tier</sub></td>
<td><img src="docs/assets/dashboard-cache-hit-rate.svg" width="320" alt="Cache hit rate dashboard panel"><br><sub>Cache hit rate</sub></td>
</tr>
<tr>
<td><img src="docs/assets/dashboard-retry-degradation.svg" width="320" alt="Retry and degradation rate dashboard panel"><br><sub>Retry / degradation rate</sub></td>
<td><img src="docs/assets/dashboard-eval-scores.svg" width="320" alt="Eval scores over time dashboard panel"><br><sub>Eval scores over time</sub></td>
<td><img src="docs/assets/dashboard-per-prompt.svg" width="320" alt="Per-prompt eval breakdown dashboard panel"><br><sub>Per-prompt eval breakdown</sub></td>
</tr>
</table>

---

## Capabilities

Every claim below is backed by something inspectable: code, a passing test, a trace, or a CI gate.

| Capability | Where it lives |
|---|---|
| **2-tier LLM routing** (Gemini Flash-Lite / Flash, tier chosen per node) | [`backend/app/llm/client.py`](backend/app/llm/client.py) |
| **Input/output guardrails** (topicality, injection, PII, grounding, no-hallucinated-booking) | [`backend/app/guardrails/`](backend/app/guardrails/) |
| **Infra retry + self-reflection reliability** (exponential backoff, circuit breaker, critique-and-retry loop) | [`backend/app/reliability/`](backend/app/reliability/), [`backend/app/orchestrator/nodes/reflection.py`](backend/app/orchestrator/nodes/reflection.py) |
| **Advanced RAG** (hybrid retrieval, query decomposition, staleness-triggered re-ingestion) | [`backend/app/rag/`](backend/app/rag/) |
| **Short/long-term memory + semantic caching** | [`backend/app/memory/`](backend/app/memory/) |
| **Real flight booking (Duffel) + provider-agnostic booking abstraction** | [`backend/app/booking/`](backend/app/booking/) |
| **Human-in-the-loop confirmation gate** (`interrupt()` — a graph edge, not a model decision) | [`backend/app/orchestrator/nodes/confirmation.py`](backend/app/orchestrator/nodes/confirmation.py) |
| **Always-on observability** (LangSmith tracing, sampled by environment) | [`backend/app/observability/`](backend/app/observability/) |
| **CI-gated eval suite** (deterministic + sampled LLM-as-judge, 40 labeled cases) | [`backend/tests/eval/`](backend/tests/eval/) |
| **Demo mode** — full narrative replay, zero live calls | [`backend/app/demo/`](backend/app/demo/) |

**Prompt versioning:** every prompt is externalized as a versioned YAML, independently eval-gated in CI, and every trace records the prompt version — a regression points at a specific prompt+version, not "the AI got worse." See [`backend/app/prompts/library/`](backend/app/prompts/library/) (17 prompts across 7 agent namespaces, each with a mirrored eval dataset under `backend/tests/eval/cases/`).

---

## Setup

### Local

```bash
# Backend
uv sync
uv run uvicorn backend.app.main:app --reload

# Frontend (separate terminal)
cd frontend && npm install && npm run dev
```

Copy `.env.example` to `.env` and fill in `GEMINI_API_KEY` and `LANGSMITH_API_KEY` at minimum. See `.env.example` for the full list (Duffel, Qdrant, Upstash Redis, Ticketmaster, etc. — everything degrades gracefully when unset).

### Docker

```bash
docker compose up --build
```

Serves the built React app from FastAPI on `:7860` (matches the Hugging Face Spaces deploy target).

### Demo mode

```bash
DEMO_MODE=true uv run uvicorn backend.app.main:app --reload
```

Replays the headline multi-passport Japan narrative from a recorded cassette — zero live external calls, so a rate limit, cold start, or flaky sandbox can never break a walkthrough. The graph runs for real (including the confirmation-gate interrupt/resume cycle); only the five external seams (tools, LLM, RAG retrieval, booking, FX) are swapped. See [`backend/app/demo/`](backend/app/demo/) and [`docs/demo-script.md`](docs/demo-script.md).

---

## Attribution

Visa/advisory data sourced from [travel.state.gov](https://travel.state.gov) and CDC travel guidance. Restaurant/attraction data from OpenStreetMap via the Overpass API, © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/). Weather from [Open-Meteo](https://open-meteo.com). Geocoding via [Nominatim](https://nominatim.org).

---

## Further reading

- [`docs/demo-script.md`](docs/demo-script.md) — the recruiter walkthrough
- [`docs/interview-prep.md`](docs/interview-prep.md) — component-to-JD-ask narratives + resume line
- [`docs/wanderwise_entire_project_plan.md`](docs/wanderwise_entire_project_plan.md) — the full engineering design doc
- [`docs/implementation-state.md`](docs/implementation-state.md) — current build state, per-phase
- [`docs/eval-report.md`](docs/eval-report.md) — eval methodology + metrics
