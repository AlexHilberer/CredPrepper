import SourcePages from './import/SourcePages.jsx';

/**
 * A question with the PDF pages it was read from beside it (when a maintainer still has to check
 * it); `children` is the question card.
 */
export default function QuestionWithSource({ question, children }) {
  const hasPages = question.source_pages?.length > 0;
  return (
    <div className={`import-item-body ${hasPages ? 'has-side' : ''}`}>
      {children}
      {hasPages && (
        <div className="import-side">
          <SourcePages pages={question.source_pages} file={question.source_file} />
        </div>
      )}
    </div>
  );
}
