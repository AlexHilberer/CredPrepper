import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import useAction from '../../shared/hooks/useAction.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import RetireDialog from './RetireDialog.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Tooltip from '../../shared/ui/Tooltip.jsx';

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
        <Tooltip
          text={
            open.length > 0 ? 'You flagged this. A maintainer will answer.' : 'Tell a maintainer something is wrong.'
          }
        >
          <button
            type="button"
            className={`card-action flag-button ${open.length > 0 ? 'is-on' : ''}`}
            aria-pressed={open.length > 0}
            onClick={onFlag}
          >
            <Icon name="flag" />
            Flag
          </button>
        </Tooltip>
      )}
      {onRetireChange && question.can_verify && (
        <Tooltip
          text={question.retired ? 'Put it back into practice and exams.' : 'Take it out of practice and exams.'}
        >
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
        </Tooltip>
      )}
      <ErrorNote error={reactivate.error} />
      {isRetiring && (
        <RetireDialog question={question} onRetired={onRetireChange} onClose={() => setIsRetiring(false)} />
      )}
    </>
  );
}
