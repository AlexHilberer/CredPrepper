import { Link } from 'react-router-dom';

/** Providers / provider / exam / current page; the last given level is plain text. */
export default function Breadcrumbs({ providerSlug, examSlug, examCode, current }) {
  return (
    <nav className="breadcrumbs" aria-label="Breadcrumb">
      <Link to="/">Providers</Link>
      {providerSlug && (
        <>
          {' '}
          /{' '}
          {examSlug ? (
            <Link to={`/${providerSlug}`} className="capitalize">
              {providerSlug}
            </Link>
          ) : (
            <span className="capitalize">{providerSlug}</span>
          )}
        </>
      )}
      {examSlug && (
        <>
          {' '}
          / {current ? <Link to={`/${providerSlug}/${examSlug}`}>{examCode ?? examSlug}</Link> : (examCode ?? examSlug)}
        </>
      )}
      {current && <> / {current}</>}
    </nav>
  );
}
