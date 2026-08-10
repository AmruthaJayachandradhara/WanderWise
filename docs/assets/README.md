# Capture checklist — dashboards + demo video

Everything in this directory is a placeholder wired into the root
[`README.md`](../../README.md) so it never renders a broken image. Replace
the files in place (same filenames) and the README needs no further edits.

## 1. Dashboard screenshots

Run the dashboard generator against a live LangSmith project with some
trace history (a few real or demo-mode runs is enough):

```bash
uv run python scripts/run_dashboards.py
```

It attempts to create charts directly via the LangSmith API; if that
endpoint isn't available on your plan, it prints a manual recipe
(**Projects → wanderwise → Monitor tab**, or **Dashboards → New Dashboard →
Add Chart**) for each panel below. Either way, screenshot the six panels
and save them over the matching placeholder, cropped to roughly 640×360:

| File | Panel | Filter |
|---|---|---|
| `dashboard-latency.svg` → `.png` | Latency (p50 / p95) | trace duration, wanderwise project |
| `dashboard-cost-by-tier.svg` → `.png` | Token cost by model tier | group by `tier` metadata tag |
| `dashboard-cache-hit-rate.svg` → `.png` | Cache hit rate | `cache_hit` field on `cache_lookup` traces |
| `dashboard-retry-degradation.svg` → `.png` | Retry / degradation rate | `degraded_flags` non-empty |
| `dashboard-eval-scores.svg` → `.png` | Eval scores over time | `run_eval.py --json-out` history |
| `dashboard-per-prompt.svg` → `.png` | Per-prompt eval breakdown | feedback keyed by `prompt_id`/`prompt_version` (`judges.py`) |

When you save real screenshots as `.png`, update the six `<img>` `src`
paths in the root README's Dashboards section to match (swap `.svg` for
`.png`) — that's the one edit needed alongside dropping the files in.

## 2. Demo video

Record the [`docs/demo-script.md`](../demo-script.md) walkthrough in demo
mode (`DEMO_MODE=true`) for reliability — a few minutes, screen + voice.
Host it (YouTube unlisted, Loom, or similar) and paste the link into the
root README's "Recorded walkthrough" line, replacing the "link pending"
placeholder text.
