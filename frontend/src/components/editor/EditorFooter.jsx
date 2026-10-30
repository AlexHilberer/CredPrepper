import { Link } from 'react-router-dom';
import ErrorSummary from './ErrorSummary.jsx';

/** Sticky action bar; on narrow screens it also holds the buttons that open the side panel. */
export default function EditorFooter({ problems, isNarrow, similarCount, isSubmitting, isEditing, canVerify, canSave, isDirty, returnUrl, onCancel, onOpenRail, onSaveAndVerify }) {
  return (
    <div className="editor-footer">
      <div className="editor-footer-group">
        <ErrorSummary problems={problems} />
        {isNarrow && (
          <>
            <button type="button" className="footer-chip" onClick={() => onOpenRail('similar')}>Similar{similarCount === null ? '' : ` (${similarCount})`}</button>
            <button type="button" className="footer-chip" onClick={() => onOpenRail('preview')}>Preview</button>
          </>
        )}
      </div>
      <div className="editor-footer-group editor-footer-end">
        {isDirty
          ? <button type="button" className="button button-text" onClick={onCancel}>Cancel</button>
          : <Link to={returnUrl} className="button button-text">Cancel</Link>}
        {canVerify && <button type="button" className="button button-text" onClick={onSaveAndVerify} disabled={isSubmitting}>Save &amp; verify</button>}
        <button type="submit" className="button button-primary" disabled={isSubmitting || !canSave}>
          {isSubmitting ? 'Saving…' : isEditing ? 'Save' : 'Submit for review'}
        </button>
      </div>
    </div>
  );
}
