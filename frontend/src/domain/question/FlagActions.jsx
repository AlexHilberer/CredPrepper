import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { FLAG_KINDS, flagKindLabel } from './flags.js';
import useAction from '../../shared/hooks/useAction.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import RetireDialog from './RetireDialog.jsx';
import Icon from '../../shared/ui/Icon.jsx';

/** Flag, retire and reactivate buttons of a question card, plus the state of the user's own open flags. */
export default function FlagActions({ question, myFlags = [], onFlag, onRetireChange }) {
  const [isRetiring, setIsRetiring] = useState(false);
  const open = myFlags.filter(flag => flag.status === 'open');
  const reactivate = useAction({ label: 'Reactivating the question', success: 'Question reactivated.' }, async () => {
    await api.retireQuestion(question.id, false, '', question.version);
    onRetireChange(question);
  });

  return (
    <>
      {open.map(flag => (
        <span key={flag.id} className="chip" title="A maintainer will answer; see My flags">
          You flagged this: {flagKindLabel(flag.kind).toLowerCase()}
        </span>
      ))}
      {onFlag && !question.retired && open.length < Object.keys(FLAG_KINDS).length && (
        <button type="button" className="card-action" onClick={onFlag}>
          <Icon name="flag" />
          Flag
        </button>
      )}
      {onRetireChange && question.can_verify && (
        <button
          type="button"
          className="card-action"
          onClick={question.retired ? reactivate.run : () => setIsRetiring(true)}
          disabled={reactivate.isBusy}
        >
          {question.retired ? (
            <>
              <Icon name="undo" />
              Reactivate
            </>
          ) : (
            <>
              <Icon name="retire" />
              Retire
            </>
          )}
        </button>
      )}
      <ErrorNote error={reactivate.error} />
      {isRetiring && (
        <RetireDialog question={question} onRetired={onRetireChange} onClose={() => setIsRetiring(false)} />
      )}
    </>
  );
}
