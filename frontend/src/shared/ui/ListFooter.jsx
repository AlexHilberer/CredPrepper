import Icon from './Icon.jsx';
import Pagination from './Pagination.jsx';

/** The bar under a long list: back to top and the page buttons (which also scroll up). */
export default function ListFooter({ page, pageCount, onChange }) {
  return (
    <div className="list-summary list-summary-bottom">
      <button
        type="button"
        className="button button-text"
        onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
      >
        <Icon name="arrow-up" />
        Back to top
      </button>
      <Pagination
        page={page}
        pageCount={pageCount}
        onChange={next => {
          onChange(next);
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
      />
    </div>
  );
}
