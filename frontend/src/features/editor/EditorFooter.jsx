import { Link } from 'react-router-dom';
import { compareCue } from '../../domain/question/similarity.js';
import ErrorSummary from './ErrorSummary.jsx';
import Icon from '../../shared/ui/Icon.jsx';

/** Sticky action bar; on narrow screens it also holds the buttons that open the side panel. */
export default function EditorFooter({
  problems,
  isNarrow,
  similar,
  isSubmitting,
  isEditing,
  canVerify,
  canSave,
  isDirty,
  returnUrl,
  onCancel,
  onOpenRail,
  onSaveUnverified,
}) {
  const { count, level } = compareCue(similar);
  return (
    <>
      <ErrorSummary problems={problems} />
      <div className="editor-footer">
        {isNarrow && (
          <div className="editor-footer-group editor-footer-chips">
            <button type="button" className="footer-chip" onClick={() => onOpenRail('preview')}>
              Preview
            </button>
            <button
              type="button"
              className={`footer-chip ${level === 'strong' ? 'is-alert' : ''}`}
              onClick={() => onOpenRail('similar')}
            >
              Compare{count === null ? '' : ` (${count})`}
            </button>
            <button type="button" className="footer-chip" onClick={() => onOpenRail('assistant')}>
              Assistant
            </button>
          </div>
        )}
        <div className="editor-footer-group editor-footer-end">
          {isDirty ? (
            <button type="button" className="button button-text" onClick={onCancel}>
              Cancel
            </button>
          ) : (
            <Link to={returnUrl} className="button button-text">
              Cancel
            </Link>
          )}
          {canVerify && (
            <button
              type="button"
              className="button button-text"
              data-saves
              onClick={onSaveUnverified}
              disabled={isSubmitting}
            >
              <Icon name="retire" />
              Save as unverified
            </button>
          )}
          <button type="submit" className="button button-primary" disabled={isSubmitting || !canSave}>
            {isSubmitting ? (
              'Saving…'
            ) : (
              <>
                <Icon name="check" />
                {isEditing ? 'Save' : 'Submit for review'}
              </>
            )}
          </button>
        </div>
      </div>
    </>
  );
}
