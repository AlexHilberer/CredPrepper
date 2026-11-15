import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import useAction from '../../shared/hooks/useAction.js';
import { formatDate } from '../../shared/lib/format.js';
import QuestionCompareDialog from './QuestionCompareDialog.jsx';
import { changedFields, previousVersion } from './changes.js';

/** Shown on a question the verifier changed: what changed, the old version beside the new one, and a way back. */
export default function PreviousVersion({ question, onRestored }) {
  const [isOpen, setIsOpen] = useState(false);
  const restore = useAction(
    { label: 'Restoring the earlier version', success: 'Earlier version restored.' },
    async () => {
      await api.restoreQuestion(question.id, question.version);
      setIsOpen(false);
      onRestored?.(question);
    },
  );
  if (!question.previous) return null;
  const before = previousVersion(question);
  const changed = changedFields(before, question);
  return (
    <div className="previous-version" role="note">
      <p>
        The verifier changed this question on {formatDate(question.previous.at)}; it needs a review.
        {changed.length > 0 && ` Changed: ${changed.join(', ')}.`}
      </p>
      <button type="button" className="button button-text" onClick={() => setIsOpen(true)}>
        Compare with the earlier version
      </button>
      {isOpen && (
        <QuestionCompareDialog
          title={`Question #${question.number}: earlier version and current version`}
          before={before}
          after={question}
          beforeTitle="Earlier version"
          afterTitle="Current version (unverified)"
          showChanges
          onClose={() => setIsOpen(false)}
        >
          {question.can_verify && onRestored && (
            <button type="button" className="button button-secondary" onClick={restore.run} disabled={restore.isBusy}>
              Restore the earlier version
            </button>
          )}
        </QuestionCompareDialog>
      )}
    </div>
  );
}
