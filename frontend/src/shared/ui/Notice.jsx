import { useLocation } from 'react-router-dom';

/** The one-line message the previous page left in the router state (`navigate(path, { state: { notice } })`). */
export default function Notice() {
  const notice = useLocation().state?.notice;
  return notice ? (
    <p className="notice" role="status">
      {notice}
    </p>
  ) : null;
}
