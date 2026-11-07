import { candidateQuestion } from './importStatus.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import QuestionCard from '../../domain/question/QuestionCard.jsx';

const readOnly = question => ({ ...question, can_edit: false, can_delete: false, can_verify: false });

/** A candidate of an import next to one existing question, to see how alike they are. */
export default function CompareDialog({ item, match, onClose }) {
  return (
    <Dialog
      title={`Question #${item.index + 1} of the import and existing question #${match.question.number}`}
      className="is-compare"
      onClose={onClose}
    >
      <div className="dialog-body compare-dialog-grid">
        <section aria-label="From the import">
          <h3 className="compare-title">From the import</h3>
          <QuestionCard question={candidateQuestion(item)} isRevealedByDefault />
        </section>
        <section aria-label="Existing question">
          <h3 className="compare-title">Existing question #{match.question.number}</h3>
          <QuestionCard question={readOnly(match.question)} isRevealedByDefault />
        </section>
      </div>
      <div className="dialog-footer dialog-footer-end">
        <button type="button" className="button button-text" onClick={onClose}>
          Close
        </button>
      </div>
    </Dialog>
  );
}
