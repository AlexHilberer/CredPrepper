/**
 * A bar split into coloured parts of `total` (`segments`: `{ value, tone, label }` with tone `success`, `danger` or
 * `primary`); what is left stays empty. The labels are the text for assistive technology.
 */
export default function StackedBar({ segments, total, label }) {
  const parts = segments.map(segment => ({
    ...segment,
    percent: total > 0 ? Math.min(100, (segment.value / total) * 100) : 0,
  }));
  return (
    <div
      className="stacked-bar"
      role="img"
      aria-label={`${label}: ${segments.map(segment => `${segment.value} ${segment.label}`).join(', ')} of ${total}`}
    >
      {parts.map(part => (
        <span key={part.label} className={`stacked-${part.tone}`} style={{ width: `${part.percent}%` }} />
      ))}
    </div>
  );
}
