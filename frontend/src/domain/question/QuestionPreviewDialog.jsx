import Dialog from '../../shared/ui/Dialog.jsx';
import { DialogFooter } from '../../shared/ui/FormBits.jsx';
import QuestionCard from './QuestionCard.jsx';
import { readOnlyQuestion } from './readOnly.js';

/** Shows a question the way users see it, answers revealed; `children` are extra footer buttons. */
export default function QuestionPreviewDialog({ question, title, onClose, children }) {
  return (
    <Dialog title={title} onClose={onClose}>
      <div className="dialog-body">
        <QuestionCard question={readOnlyQuestion(question)} isRevealedByDefault />
      </div>
      <DialogFooter onClose={onClose}>{children}</DialogFooter>
    </Dialog>
  );
}
