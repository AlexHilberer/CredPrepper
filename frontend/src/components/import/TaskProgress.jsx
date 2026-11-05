/**
 * A visible "something is happening" banner: spinner, what is going on and a bar (a moving one
 * until the numbers are known).
 */
export default function TaskProgress({ title, done = 0, total = 0, note }) {
  const isKnown = total > 0;
  const percent = isKnown ? Math.min(100, Math.round((done / total) * 100)) : 0;
  return (
    <div className="task-progress" role="status">
      <div className="task-progress-head">
        <span className="task-spinner" aria-hidden="true" />
        <strong>{title}</strong>
        {isKnown && (
          <span className="hint">
            {done} of {total}
          </span>
        )}
      </div>
      <div
        className={`progress-bar ${isKnown ? '' : 'is-indeterminate'}`}
        role="progressbar"
        aria-label={title}
        aria-valuemin={0}
        aria-valuemax={isKnown ? total : undefined}
        aria-valuenow={isKnown ? done : undefined}
      >
        <span style={isKnown ? { width: `${percent}%` } : undefined} />
      </div>
      {note && <p className="hint">{note}</p>}
    </div>
  );
}
