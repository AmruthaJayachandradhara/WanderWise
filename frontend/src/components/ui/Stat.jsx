export function Stat({ label, value, hint }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-xs uppercase tracking-wide text-ink-faint">{label}</span>
      <span className="text-sm font-semibold text-ink">{value}</span>
      {hint && <span className="text-xs text-ink-dim">{hint}</span>}
    </div>
  );
}
