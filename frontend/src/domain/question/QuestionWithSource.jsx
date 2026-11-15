import PreviousVersion from './PreviousVersion.jsx';
import SourcePages from './SourcePages.jsx';

/**
 * A question with the PDF pages it was read from beside it (when a maintainer still has to check
 * it), and the earlier version when the verifier changed the question; `children` is the question card.
 */
export default function QuestionWithSource({ question, onRestored, children }) {
  const hasPages = question.source_pages?.length > 0;
  return (
    <div className={`import-item-body ${hasPages ? 'has-side' : ''}`}>
      <div className="import-item-main">
        <PreviousVersion question={question} onRestored={onRestored} />
        {children}
      </div>
      {hasPages && (
        <div className="import-side">
          <SourcePages pages={question.source_pages} file={question.source_file} />
        </div>
      )}
    </div>
  );
}
