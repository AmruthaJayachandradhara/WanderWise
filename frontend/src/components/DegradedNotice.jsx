// The graceful-degradation story made visible: when a tool or the LLM
// fell back to a cached/stubbed result, say so honestly instead of
// hanging or showing a raw error.
export function DegradedNotice({ children }) {
  return (
    <div
      role="status"
      className="flex items-start gap-2 rounded-card border border-warn-soft bg-warn-soft px-3 py-2 text-sm text-warn"
    >
      <span aria-hidden="true">⚠</span>
      <span>{children}</span>
    </div>
  );
}
