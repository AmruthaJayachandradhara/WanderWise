"""Demo mode (Phase 6) — record/replay cassette for the headline narrative.

DEMO_RECORD=true captures real responses at five seams (tools, LLM, RAG
retrieval, booking, FX) into a cassette file. DEMO_MODE=true replays from
that cassette instead of calling the network — the graph still runs for
real, the confirmation gate still interrupts, LangSmith still traces; only
the external I/O is swapped.

See cassette.py for the storage format, record.py / replay.py for the two
call-time modes, and each seam's own module for how it plugs in
(backend/app/tools/base.py, backend/app/llm/client.py,
backend/app/rag/retriever.py, backend/app/booking/fixture_provider.py,
backend/app/orchestrator/nodes/budget.py).
"""
