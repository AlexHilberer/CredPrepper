import Dialog from '../../shared/ui/Dialog.jsx';
import QuestionCompare from './QuestionCompare.jsx';

/** Two versions of a question in a dialog; `children` are extra footer actions, `showChanges` lists the changed fields. */
export default function QuestionCompareDialog({ title, onClose, children, ...compare }) {
  return (
    <Dialog title={title} className="is-compare" onClose={onClose}>
      <div className="dialog-body">
        <QuestionCompare {...compare} />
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
