import QuestionCard from './QuestionCard.jsx';
import { changedFields } from './changes.js';
import { readOnlyQuestion } from './readOnly.js';

/** Two versions of a question side by side (stacked on a phone); `showChanges` adds the list of changed fields. */
export default function QuestionCompare({
  before,
  after,
  beforeTitle,
  afterTitle,
  beforeLabel,
  afterLabel,
  showChanges,
}) {
  const changed = showChanges ? changedFields(before, after) : null;
  return (
    <>
      {changed && (
        <p className="hint" role="status">
          {changed.length > 0 ? `Changed: ${changed.join(', ')}.` : 'The two versions read the same.'}
        </p>
      )}
      <div className="compare-dialog-grid">
        <section aria-label={beforeLabel ?? beforeTitle}>
          <h3 className="compare-title">{beforeTitle}</h3>
          <QuestionCard question={readOnlyQuestion(before)} isRevealedByDefault isExplanationOpen />
        </section>
        <section aria-label={afterLabel ?? afterTitle}>
          <h3 className="compare-title">{afterTitle}</h3>
          <QuestionCard question={readOnlyQuestion(after)} isRevealedByDefault isExplanationOpen />
        </section>
      </div>
    </>
  );
}
