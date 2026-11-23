import { Link } from 'react-router-dom';
import Icon from './Icon.jsx';

/**
 * The heading of a page (with an optional `help` tip beside it) and a close button on the right: it goes to `to`
 * (the main page unless said otherwise), or calls `onClose` when the page must ask first.
 */
export default function PageTitle({ children, help, to = '/', onClose }) {
  const label = to === '/' ? 'Close and go to the main page' : 'Close';
  return (
    <div className="page-title">
      <h1 className={help ? 'with-tip' : undefined}>
        {children}
        {help}
      </h1>
      {onClose ? (
        <button type="button" className="page-close" onClick={onClose} aria-label="Close" title="Close">
          <Icon name="close" />
        </button>
      ) : (
        <Link to={to} className="page-close" aria-label={label} title="Close">
          <Icon name="close" />
        </Link>
      )}
    </div>
  );
}
