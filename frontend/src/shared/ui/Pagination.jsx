import { GAP, pageNumbers } from '../lib/pagination.js';

export default function Pagination({ page, pageCount, onChange }) {
  return (
    <nav className="pagination" aria-label="Pages">
      <button
        type="button"
        className="icon-button"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
        aria-label="Previous page"
      >
        ‹
      </button>
      {pageNumbers(page, pageCount).map((number, index) =>
        number === GAP ? (
          <span key={`gap-${index}`} className="page-gap">
            {GAP}
          </span>
        ) : (
          <button
            key={number}
            type="button"
            className={`page-button ${number === page ? 'is-current' : ''}`}
            aria-current={number === page ? 'page' : undefined}
            onClick={() => onChange(number)}
          >
            {number}
          </button>
        ),
      )}
      <button
        type="button"
        className="icon-button"
        onClick={() => onChange(page + 1)}
        disabled={page >= pageCount}
        aria-label="Next page"
      >
        ›
      </button>
    </nav>
  );
}
