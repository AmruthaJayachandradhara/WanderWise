import { Card } from "./ui/Card";
import { Badge } from "./ui/Badge";

function formatDate(iso) {
  if (!iso) return "unknown date";
  try {
    return new Date(iso).toLocaleDateString([], { year: "numeric", month: "short", day: "numeric" });
  } catch {
    return iso;
  }
}

// The structured counterpart to the "verify before travel" warning the
// backend appends as text to visa_answer (backend/app/agents/rag.py) —
// surfaced here as its own banner plus per-source last_verified dates,
// since RAG is one tool among many and its outputs need to carry proof.
export function Citations({ visaAnswer, citations, ragStale }) {
  if (!visaAnswer && (!citations || citations.length === 0)) return null;

  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-ink">Visa & advisory</h3>
        {ragStale && <Badge variant="warn">verify before travel</Badge>}
      </div>

      {visaAnswer && <p className="whitespace-pre-wrap text-sm text-ink-dim">{visaAnswer}</p>}

      {citations && citations.length > 0 && (
        <ul className="flex flex-col gap-1.5 border-t border-border pt-2">
          {citations.map((c, i) => (
            <li key={i} className="text-xs text-ink-faint">
              <a
                href={c.source_url}
                target="_blank"
                rel="noreferrer"
                className="text-accent underline underline-offset-2"
              >
                {c.subject || c.source_url}
              </a>
              {" · last verified "}
              {formatDate(c.last_verified)}
              {c.advisory_level && <> · advisory level {c.advisory_level}</>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
