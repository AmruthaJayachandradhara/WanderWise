"""FastAPI application — entry point for the WanderWise backend.

Routes:
  GET  /health      — liveness check (used by HF Spaces + CI)
  POST /api/chat    — streams graph progress + final answer via SSE
  GET  /            — serves the built React app (static files)

The chat endpoint streams one SSE event per graph node (progress) plus a
final "done" event carrying the assembled summary and tier metadata.
Streaming is wired now even though Phase 1 is fast — later phases stack
tools, guardrails, and retries, and streaming partials hides that latency.
"""

import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.app.config import settings
from backend.app.logging_config import setup_logging
from backend.app.observability.tracing import init_tracing
from backend.app.orchestrator.graph import graph
from backend.app.reservation_service.service import app as reservation_app

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.LOG_LEVEL)
    init_tracing()
    logger.info("WanderWise backend starting on port %d", settings.APP_PORT)
    yield
    logger.info("WanderWise backend shutting down")


app = FastAPI(title="WanderWise", version="0.1.0", lifespan=lifespan)


# --- Health check ---

@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})


# --- Chat endpoint ---

class ChatRequest(BaseModel):
    query: str
    user_id: str | None = None    # defaults to demo user; auth-ready seam
    thread_id: str | None = None  # checkpoint thread; generated if absent


class ResumeRequest(BaseModel):
    thread_id: str
    approved: bool


def _citations(rag_results: list[dict] | None) -> list[dict]:
    """Project retrieved chunks into a compact, frontend-shaped citation list.

    Chunk `text` can be large and isn't meant for direct display, so this
    keeps only what Citations.jsx needs, deduped by source_url (a query can
    retrieve multiple overlapping chunks from the same source).
    """
    if not rag_results:
        return []
    seen: set[str] = set()
    out: list[dict] = []
    for chunk in rag_results:
        source_url = chunk.get("source_url", "")
        if source_url in seen:
            continue
        seen.add(source_url)
        out.append({
            "subject": chunk.get("subject"),
            "source_url": source_url,
            "last_verified": chunk.get("last_verified"),
            "advisory_level": chunk.get("advisory_level"),
            "collection": chunk.get("collection"),
            "score": chunk.get("score"),
            "snippet": (chunk.get("text") or "")[:200],
        })
    return out


async def _stream_graph(graph_input, thread_id: str) -> AsyncGenerator[dict, None]:
    """Stream one graph run (fresh or resumed) as SSE events.

    Emits `progress` per node, `interrupt` when the confirmation gate
    pauses the run (stream ends — resume via POST /api/chat/resume), and
    `done` with the accumulated state otherwise.
    """
    config = {"configurable": {"thread_id": thread_id}}
    accumulated: dict = {}

    # stream_mode="updates" yields {node_name: {key: value, ...}} per step
    async for chunk in graph.astream(graph_input, config=config, stream_mode="updates"):
        if "__interrupt__" in chunk:
            payload = chunk["__interrupt__"][0].value
            yield {
                "event": "interrupt",
                "data": json.dumps({
                    "thread_id": thread_id,
                    "pending_actions": payload.get("pending_actions", []),
                    "email_draft": payload.get("email_draft"),
                }),
            }
            return  # run is paused at the checkpoint — no "done" yet
        for node_name, node_output in chunk.items():
            if node_output:
                accumulated.update(node_output)
                yield {
                    "event": "progress",
                    "data": json.dumps({"node": node_name, "status": "done"}),
                }

    yield {
        "event": "done",
        "data": json.dumps({
            "thread_id": thread_id,
            "summary": accumulated.get("summary", ""),
            "location": accumulated.get("location", ""),
            "router_tier": accumulated.get("router_tier", ""),
            "assemble_tier": accumulated.get("assemble_tier", ""),
            "degraded": accumulated.get("degraded", False),
            "weather": accumulated.get("weather"),
            "flights": accumulated.get("flights"),
            "flights_degraded": accumulated.get("flights_degraded", False),
            "hotels": accumulated.get("hotels"),
            "hotels_degraded": accumulated.get("hotels_degraded", False),
            "visa_answer": accumulated.get("visa_answer"),
            "citations": _citations(accumulated.get("rag_results")),
            "rag_degraded": accumulated.get("rag_degraded", False),
            "rag_stale": accumulated.get("rag_stale", False),
            "budget_breakdown": accumulated.get("budget_breakdown"),
            "selected_flight": accumulated.get("selected_flight"),
            "selected_hotel": accumulated.get("selected_hotel"),
            "selected_restaurant": accumulated.get("selected_restaurant"),
            "restaurants": accumulated.get("restaurants"),
            "events": accumulated.get("events"),
            "activities_degraded": accumulated.get("activities_degraded", False),
            "sub_queries": accumulated.get("sub_queries"),
            "degraded_flags": accumulated.get("degraded_flags", []),
            "output_verdict": accumulated.get("output_verdict"),
            "cache_hit": accumulated.get("cache_hit", False),
            "cache_source": accumulated.get("cache_source"),
            "reflection_attempts": accumulated.get("reflection_attempts", 0),
            "confirmations": accumulated.get("confirmations"),
            "calendar_ics": accumulated.get("calendar_ics"),
            "email_draft": accumulated.get("email_draft"),
            "email_status": accumulated.get("email_status", "none"),
            "demo_mode": settings.DEMO_MODE,
        }),
    }


@app.post("/api/chat")
async def chat(request: ChatRequest):
    """Stream graph progress events; pauses at the confirmation gate."""
    user_id = request.user_id or settings.DEMO_USER_ID
    thread_id = request.thread_id or uuid.uuid4().hex

    initial_state = {
        "user_id": user_id,
        "query": request.query,
    }
    return EventSourceResponse(_stream_graph(initial_state, thread_id))


@app.post("/api/chat/resume")
async def chat_resume(request: ResumeRequest):
    """Resume a run paused at the confirmation gate with the user's decision."""
    logger.info(
        "Resuming thread %s: approved=%s", request.thread_id, request.approved
    )
    command = Command(resume={"approved": request.approved})
    return EventSourceResponse(_stream_graph(command, request.thread_id))


# --- Mock reservation service (Phase 4) ---
# Mounted sub-app: live and curl-able on the deployed Space at /reservation,
# same code that runs standalone in docker-compose.
app.mount("/reservation", reservation_app)


# --- Serve React static build ---
# Mounted last so API routes take precedence.
# frontend/dist is built by the Dockerfile; in dev the React dev server handles /
_dist = settings.FRONTEND_DIST_DIR
if os.path.isdir(_dist):
    app.mount("/", StaticFiles(directory=_dist, html=True), name="static")
    logger.info("Serving frontend from %s", _dist)
