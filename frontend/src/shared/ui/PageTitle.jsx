import { Link } from 'react-router-dom';
import Icon from './Icon.jsx';

/** The heading of a menu page (with an optional `help` tip beside it) and a close button on the right that goes back to the main page. */
export default function PageTitle({ children, help }) {
  return (
    <div className="page-title">
      <h1 className={help ? 'with-tip' : undefined}>
        {children}
        {help}
      </h1>
      <Link to="/" className="page-close" aria-label="Close and go to the main page" title="Close">
        <Icon name="close" />
      </Link>
    </div>
  );
}
