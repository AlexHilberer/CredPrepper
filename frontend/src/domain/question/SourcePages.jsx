import { useState } from 'react';
import { pagesLabel } from './pagesLabel.js';
import Dialog from '../../shared/ui/Dialog.jsx';

/** The page entries of an import candidate: its page numbers with the URLs the import serves them at. */
export const importPages = (jobId, numbers) =>
  (numbers ?? []).map(page => ({ page, url: `/api/imports/${jobId}/pages/${page}/` }));

/** The pages of the PDF a candidate was read from, beside the question: a bigger view of one page on click. */
export default function SourcePages({ pages, file }) {
  const [viewed, setViewed] = useState(null);
  if (!pages?.length) return null;
  const numbers = pages.map(entry => entry.page);
  const urlOf = number => pages.find(entry => entry.page === number).url;
  const position = viewed === null ? -1 : numbers.indexOf(viewed);

  return (
    <aside className="import-pages" aria-label="Source pages">
      <h4 className="import-pages-title">
        Source pages ({pagesLabel(numbers)}){file ? ` · ${file}` : ''}
      </h4>
      <ul className="import-page-strip">
        {numbers.map(page => (
          <li key={page}>
            <button
              type="button"
              className="import-page-thumb"
              onClick={() => setViewed(page)}
              aria-label={`Open page ${page}`}
            >
              <img src={urlOf(page)} alt={`Page ${page} of the PDF`} loading="lazy" />
              <span>Page {page}</span>
            </button>
          </li>
        ))}
      </ul>
      {viewed !== null && (
        <Dialog title={`Page ${viewed} of the PDF`} className="is-wide" onClose={() => setViewed(null)}>
          <div className="dialog-body">
            <img className="import-page-full" src={urlOf(viewed)} alt={`Page ${viewed} of the PDF`} />
          </div>
          <div className="dialog-footer dialog-footer-end">
            <button
              type="button"
              className="button button-text"
              disabled={position <= 0}
              onClick={() => setViewed(numbers[position - 1])}
            >
              Previous page
            </button>
            <button
              type="button"
              className="button button-text"
              disabled={position >= numbers.length - 1}
              onClick={() => setViewed(numbers[position + 1])}
            >
              Next page
            </button>
            <button type="button" className="button button-text" onClick={() => setViewed(null)}>
              Close
            </button>
          </div>
        </Dialog>
      )}
    </aside>
  );
}
