import { exampleQuestion } from '../../typeExamples.js';
import { TYPE_LABELS } from '../../questionTypes.js';
import Dialog from '../Dialog.jsx';
import QuestionCard from '../QuestionCard.jsx';

/** A working sample of the chosen question type, so people see what they are about to build. */
export default function ExampleDialog({ type, onClose }) {
  return (
    <Dialog title={`Example: ${TYPE_LABELS[type].toLowerCase()} question`} onClose={onClose}>
      <div className="dialog-body">
        <p className="hint">This is only a sample, nothing is saved. Try it, then write your own question.</p>
        <QuestionCard question={{ ...exampleQuestion(type), can_edit: false, can_delete: false }} isRevealedByDefault={false} isExplanationOpen />
      </div>
      <div className="dialog-footer dialog-footer-end">
        <button type="button" className="button button-text" onClick={onClose}>Close</button>
      </div>
    </Dialog>
  );
}
