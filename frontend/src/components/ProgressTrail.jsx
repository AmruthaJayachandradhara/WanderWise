import { nodeLabel } from "../lib/nodeLabels";

export function ProgressTrail({ nodes }) {
  if (!nodes || nodes.length === 0) return null;
  const current = nodes[nodes.length - 1];

  return (
    <div className="flex flex-col gap-1.5" aria-live="polite">
      <p className="text-sm text-ink-dim">{nodeLabel(current)}</p>
      <div className="flex flex-wrap gap-1">
        {nodes.map((node, i) => (
          <span
            key={`${node}-${i}`}
            className="rounded-full bg-accent-soft px-2 py-0.5 text-xs text-accent"
          >
            {nodeLabel(node)}
          </span>
        ))}
      </div>
    </div>
  );
}
