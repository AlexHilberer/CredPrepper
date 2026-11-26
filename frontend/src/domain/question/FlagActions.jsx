import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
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
      {onFlag && !question.retired && (
        <button
          type="button"
          className={`card-action flag-button ${open.length > 0 ? 'is-on' : ''}`}
          aria-pressed={open.length > 0}
          title={
            open.length > 0
              ? 'You flagged this; a maintainer will answer (see My flags). You can send another.'
              : 'Tell a maintainer that something is wrong with this question.'
          }
          onClick={onFlag}
        >
          <Icon name="flag" />
          Flag
        </button>
      )}
      {onRetireChange && question.can_verify && (
        <button
          type="button"
          className="card-action"
          title={
            question.retired
              ? 'Put this question back into practice and exams.'
              : 'Take this question out of practice and exams because it is no longer valid.'
          }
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
