# WanderWise frontend

React 19 + Vite + Tailwind v4. Talks to the FastAPI backend over SSE
(`/api/chat`, `/api/chat/resume`) — see `src/api/chat.js` and
`src/hooks/useStream.js`.

```bash
npm install
npm run dev      # dev server on :5173, proxies /api to localhost:8000
npm run lint
npm run build     # outputs dist/, served by the backend in prod (see backend/app/main.py)
```

See the repo root [`README.md`](../README.md) for the full system overview
and [`docs/architecture.mmd`](../docs/architecture.mmd) for how this fits
into the LangGraph orchestrator.
