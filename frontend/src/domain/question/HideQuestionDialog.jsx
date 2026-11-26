import { useState } from 'react';
import useAction from '../../shared/hooks/useAction.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import { DialogFooter } from '../../shared/ui/FormBits.jsx';

/**
 * The delete popup of a question in a study mode: everybody can hide it for themselves; people who may delete it
 * (`canDelete`) can also remove it for everyone.
 */
export default function HideQuestionDialog({ question, canDelete, onHide, onDelete, onClose }) {
  const [choice, setChoice] = useState('me');
  const confirm = useAction(async () => {
    await (choice === 'me' ? onHide() : onDelete());
    onClose();
  });
  const where = question.exam_code ?? 'this exam';
  return (
    <Dialog title={`Hide question ${question.number}?`} onClose={onClose} isBusy={confirm.isBusy}>
      <div className="dialog-body">
        <div className="flag-kinds" role="radiogroup" aria-label="Hide or delete">
          <label className={`flag-kind ${choice === 'me' ? 'is-selected' : ''}`}>
            <input type="radio" name="remove" checked={choice === 'me'} onChange={() => setChoice('me')} />
            <strong>Hide it for me</strong>
            <span>
              Only you stop seeing question {question.number} of {where}, in every study mode. Others keep it, and you
              can bring it back in Statistics. Admins can see which questions people hide, to find bad ones.
            </span>
          </label>
          {canDelete && (
            <label className={`flag-kind ${choice === 'all' ? 'is-selected' : ''}`}>
              <input type="radio" name="remove" checked={choice === 'all'} onChange={() => setChoice('all')} />
              <strong>Delete it for everyone</strong>
              <span>
                It moves to the trash and disappears for everyone, from practice, exams and PDFs. An admin can restore
                it from Deleted items.
              </span>
            </label>
          )}
        </div>
        <ErrorNote error={confirm.error} />
      </div>
      <DialogFooter
        onClose={onClose}
        isBusy={confirm.isBusy}
        submitLabel={choice === 'me' ? 'Hide question' : 'Delete question'}
        tone={choice === 'me' ? 'primary' : 'danger'}
        onSubmit={confirm.run}
      />
    </Dialog>
  );
}
