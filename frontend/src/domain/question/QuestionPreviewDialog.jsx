import Dialog from '../../shared/ui/Dialog.jsx';
import QuestionCard from './QuestionCard.jsx';
import { readOnlyQuestion } from './readOnly.js';

/** Shows a question the way users see it, answers revealed; `children` are extra footer buttons. */
export default function QuestionPreviewDialog({ question, title, onClose, children }) {
  return (
    <Dialog title={title} onClose={onClose}>
      <div className="dialog-body">
        <QuestionCard question={readOnlyQuestion(question)} isRevealedByDefault />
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
