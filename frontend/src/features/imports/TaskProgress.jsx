import ProgressBar from '../../shared/ui/ProgressBar.jsx';

/**
 * A visible "something is happening" banner: spinner, what is going on and a bar (a moving one
 * until the numbers are known).
 */
export default function TaskProgress({ title, done = 0, total = 0, note }) {
  const isKnown = total > 0;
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
      <ProgressBar done={done} total={total} label={title} />
      {note && <p className="hint">{note}</p>}
    </div>
  );
}
