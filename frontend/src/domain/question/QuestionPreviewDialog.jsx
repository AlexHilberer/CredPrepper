import Dialog from '../../shared/ui/Dialog.jsx';
import QuestionCard from './QuestionCard.jsx';

/** Shows a question the way users see it, answers revealed; `children` are extra footer buttons. */
export default function QuestionPreviewDialog({ question, title, onClose, children }) {
  return (
    <Dialog title={title} onClose={onClose}>
      <div className="dialog-body">
        <QuestionCard
          question={{ ...question, can_edit: false, can_delete: false, can_verify: false }}
          isRevealedByDefault
        />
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
