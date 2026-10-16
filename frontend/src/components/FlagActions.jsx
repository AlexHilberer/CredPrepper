import { useState } from 'react';
import { api } from '../api.js';
import { FLAG_KINDS } from '../flags.js';

/** Flag, retire and reactivate buttons of a question card, plus the state of the user's own open flags. */
export default function FlagActions({ question, myFlags = [], onFlag, onRetireChange }) {
  const [isBusy, setIsBusy] = useState(false);
  const open = myFlags.filter(flag => flag.status === 'open');

  async function toggleRetired() {
    const reason = question.retired ? '' : window.prompt('Why is this question retired? (optional)') ?? null;
    if (reason === null) return;
    setIsBusy(true);
    try {
      await api.retireQuestion(question.id, !question.retired, reason);
      onRetireChange(question);
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <>
      {open.map(flag => <span key={flag.id} className="chip chip-muted" title="A maintainer will answer; see My flags">You flagged this: {FLAG_KINDS[flag.kind].label.toLowerCase()}</span>)}
      {onFlag && !question.retired && open.length < Object.keys(FLAG_KINDS).length && <button type="button" className="card-action" onClick={onFlag}>Flag</button>}
      {onRetireChange && question.can_verify && (
        <button type="button" className="card-action" onClick={toggleRetired} disabled={isBusy}>{question.retired ? 'Reactivate' : 'Retire'}</button>
      )}
    </>
  );
}
