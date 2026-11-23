import { formatDateTime } from '../../shared/lib/format.js';
import Chip from '../../shared/ui/Chip.jsx';
import { flagKindLabel } from '../../domain/question/flags.js';
import { buildThread } from './flagThread.js';

/** The conversation about a flag: the appeal, the messages and the decision, as chat bubbles. */
export default function FlagThread({ flag, isOwner, skipAppeal = false }) {
  const { entries: all, decision } = buildThread(flag, { isOwner });
  const entries = skipAppeal ? all.slice(1) : all;
  return (
    <ol className="flag-thread">
      {entries.map(entry => (
        <li key={entry.key} className={`flag-bubble ${entry.isMine ? 'is-mine' : 'is-theirs'}`}>
          <div className="flag-bubble-head">
            <strong>{entry.author}</strong>
            {entry.type === 'appeal' && <Chip>{flagKindLabel(flag.kind)}</Chip>}
            <span className="hint">
              {formatDateTime(entry.at)}
              {entry.isEdited ? ' · edited' : ''}
            </span>
          </div>
          <p>{entry.text}</p>
        </li>
      ))}
      {decision ? (
        <li className={`flag-decision ${decision.isAccepted ? 'is-accepted' : 'is-denied'}`}>
          <strong>{decision.isAccepted ? 'Accepted' : 'Denied'}</strong>
          <span className="hint">
            {decision.by ? `by ${decision.by} · ` : ''}
            {formatDateTime(decision.at)}
          </span>
          {decision.isRetired && <span>The question was retired.</span>}
        </li>
      ) : (
        all.length === 1 && (
          <li className="flag-waiting">No answer yet. A maintainer reads your flag and answers it here.</li>
        )
      )}
    </ol>
  );
}
