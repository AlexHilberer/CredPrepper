import Dialog from '../../shared/ui/Dialog.jsx';
import QuestionCard from './QuestionCard.jsx';
import { changedFields } from './changes.js';

const readOnly = question => ({ ...question, can_edit: false, can_delete: false, can_verify: false });

/** Two versions of a question side by side (stacked on a phone); `children` are extra footer actions. */
export default function QuestionCompareDialog({ before, after, beforeTitle, afterTitle, title, onClose, children }) {
  const changed = changedFields(before, after);
  return (
    <Dialog title={title} className="is-compare" onClose={onClose}>
      <div className="dialog-body">
        <p className="hint" role="status">
          {changed.length > 0 ? `Changed: ${changed.join(', ')}.` : 'The two versions read the same.'}
        </p>
        <div className="compare-dialog-grid">
          <section aria-label={beforeTitle}>
            <h3 className="compare-title">{beforeTitle}</h3>
            <QuestionCard question={readOnly(before)} isRevealedByDefault isExplanationOpen />
          </section>
          <section aria-label={afterTitle}>
            <h3 className="compare-title">{afterTitle}</h3>
            <QuestionCard question={readOnly(after)} isRevealedByDefault isExplanationOpen />
          </section>
        </div>
      </div>
      <div className="dialog-footer dialog-footer-end">
        {children}
        <button type="button" className="button button-text" onClick={onClose}>
          Close
        </button>
      </div>
    </Dialog>
  );
}
