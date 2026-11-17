import HelpTip from '../../shared/ui/HelpTip.jsx';
import { ADMIN_HELP } from './adminHelp.js';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ACTIVITY_KINDS, DEFAULT_ACTIVITY_KINDS, PAGE, toggleKind } from './activityKinds.js';
import { api } from '../../shared/lib/api.js';
import Status from '../../shared/ui/Status.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import useFetch from '../../shared/hooks/useFetch.js';
import useIsStale from '../../shared/hooks/useIsStale.js';

const KIND_LABELS = Object.fromEntries(ACTIVITY_KINDS.map(kind => [kind.id, kind.label]));

/**
 * Admin → Activity: what people added, verified, imported and flagged, newest first; every entry
 * opens the page where it can be handled.
 */
export default function ActivityLog() {
  const [kinds, setKinds] = useState(DEFAULT_ACTIVITY_KINDS);
  const [limit, setLimit] = useState(PAGE);
  const log = useFetch(() => api.activity({ kinds, limit }), [kinds.join(','), limit]);
  const change = next => {
    setKinds(next);
    setLimit(PAGE);
  };
  const isSwitching = useIsStale(log.data, kinds.join(','));
  const data = isSwitching ? null : log.data;
  const entries = data?.results ?? [];

  return (
    <section className="exam-panel admin-card">
      <h2 className="panel-title with-tip">
        Activity
        <HelpTip label="the activity filters">{ADMIN_HELP.activity}</HelpTip>
      </h2>
      <p className="hint">Who added, verified, imported and flagged what. Open an entry to look at it.</p>
      <fieldset className="activity-filters">
        <legend>Show</legend>
        <div className="activity-chips">
          {ACTIVITY_KINDS.map(kind => (
            <label key={kind.id} className="activity-chip">
              <input
                type="checkbox"
                checked={kinds.includes(kind.id)}
                onChange={() => change(toggleKind(kinds, kind.id))}
              />
              <span>{kind.label}</span>
            </label>
          ))}
        </div>
        <div className="activity-filter-actions">
          <button
            type="button"
            className="button button-text"
            disabled={kinds.length === ACTIVITY_KINDS.length}
            onClick={() => change(ACTIVITY_KINDS.map(kind => kind.id))}
          >
            Select all
          </button>
          <button
            type="button"
            className="button button-text"
            disabled={kinds.join(',') === DEFAULT_ACTIVITY_KINDS.join(',')}
            onClick={() => change(DEFAULT_ACTIVITY_KINDS)}
          >
            Reset
          </button>
        </div>
      </fieldset>
      <p className="hint" role="status">
        {data ? `${data.count} ${data.count === 1 ? 'entry' : 'entries'}` : ''}
      </p>
      <Status isLoading={(log.isLoading && !log.data) || isSwitching} error={log.error} />
      {data && entries.length === 0 && <p className="message">Nothing happened yet.</p>}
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
      {data && data.count > entries.length && (
        <div>
          <button type="button" className="button button-text" onClick={() => setLimit(limit + PAGE)}>
            Show more ({data.count - entries.length} older)
          </button>
        </div>
      )}
    </section>
  );
}
