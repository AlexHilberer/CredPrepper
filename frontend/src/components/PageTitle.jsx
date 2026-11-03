import { Link } from 'react-router-dom';
import Icon from './Icon.jsx';

/** The heading of a menu page, with a close button on the right that goes back to the main page. */
export default function PageTitle({ children }) {
  return (
    <div className="page-title">
      <h1>{children}</h1>
      <Link to="/" className="page-close" aria-label="Close and go to the main page" title="Close">
        <Icon name="close" />
      </Link>
    </div>
  );
}
