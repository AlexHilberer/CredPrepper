import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ACTIVITY_KINDS, DEFAULT_ACTIVITY_KINDS, PAGE, toggleKind } from './activityKinds.js';
import { api } from '../../shared/lib/api.js';
import Status from '../../shared/ui/Status.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import useFetch from '../../shared/hooks/useFetch.js';

const KIND_LABELS = Object.fromEntries(ACTIVITY_KINDS.map(kind => [kind.id, kind.label]));

/**
 * Admin → Activity: what people added, verified, imported and flagged, newest first; every entry
 * opens the page where it can be handled.
 */
export default function ActivityLog() {
  const [kinds, setKinds] = useState(DEFAULT_ACTIVITY_KINDS);
  const [limit, setLimit] = useState(PAGE);
  const log = useFetch(() => api.activity({ kinds, limit }), [kinds.join(','), limit]);
  const entries = log.data?.results ?? [];

  return (
    <section className="exam-panel admin-card">
      <h2 className="panel-title">Activity</h2>
      <p className="hint">Who added, verified, imported and flagged what. Open an entry to look at it.</p>
      <div className="activity-filters" role="group" aria-label="What to show">
        {ACTIVITY_KINDS.map(kind => (
          <button
            key={kind.id}
            type="button"
            className={`filter-button ${kinds.includes(kind.id) ? 'is-active' : ''}`}
            aria-pressed={kinds.includes(kind.id)}
            onClick={() => {
              setKinds(toggleKind(kinds, kind.id));
              setLimit(PAGE);
            }}
          >
            {kind.label}
          </button>
        ))}
      </div>
      <Status isLoading={log.isLoading && !log.data} error={log.error} />
      {log.data && entries.length === 0 && <p className="message">Nothing happened yet.</p>}
      <ul className="activity-list">
        {entries.map(entry => (
          <li key={entry.id}>
            <time className="hint" dateTime={entry.when}>
              {formatDateTime(entry.when)}
            </time>
            <span className="chip">{KIND_LABELS[entry.kind] ?? entry.kind}</span>
            <Link to={entry.link}>{entry.text}</Link>
          </li>
        ))}
      </ul>
      {log.data && log.data.count > entries.length && (
        <div>
          <button type="button" className="button button-text" onClick={() => setLimit(limit + PAGE)}>
            Show more ({log.data.count - entries.length} older)
          </button>
        </div>
      )}
    </section>
  );
}
