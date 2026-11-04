import { useState } from 'react';
import { pagesLabel } from '../../importStatus.js';
import Dialog from '../Dialog.jsx';

const pageUrl = (jobId, page) => `/api/imports/${jobId}/pages/${page}/`;

/** The pages of the PDF a candidate was read from: thumbnails once opened, a bigger view of one page on click. */
export default function SourcePages({ jobId, pages }) {
  const [isOpen, setIsOpen] = useState(false);
  const [viewed, setViewed] = useState(null);
  if (!pages?.length) return null;
  const position = viewed === null ? -1 : pages.indexOf(viewed);

  return (
    <details className="import-matches import-pages" onToggle={event => setIsOpen(event.currentTarget.open)}>
      <summary>Source pages ({pagesLabel(pages)})</summary>
      {isOpen && (
        <ul className="import-page-strip">
          {pages.map(page => (
            <li key={page}>
              <button type="button" className="import-page-thumb" onClick={() => setViewed(page)} aria-label={`Open page ${page}`}>
                <img src={pageUrl(jobId, page)} alt={`Page ${page} of the PDF`} loading="lazy" />
                <span>Page {page}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {viewed !== null && (
        <Dialog title={`Page ${viewed} of the PDF`} className="is-wide" onClose={() => setViewed(null)}>
          <div className="dialog-body"><img className="import-page-full" src={pageUrl(jobId, viewed)} alt={`Page ${viewed} of the PDF`} /></div>
          <div className="dialog-footer dialog-footer-end">
            <button type="button" className="button button-text" disabled={position <= 0} onClick={() => setViewed(pages[position - 1])}>Previous page</button>
            <button type="button" className="button button-text" disabled={position >= pages.length - 1} onClick={() => setViewed(pages[position + 1])}>Next page</button>
            <button type="button" className="button button-text" onClick={() => setViewed(null)}>Close</button>
          </div>
        </Dialog>
      )}
    </details>
  );
}
