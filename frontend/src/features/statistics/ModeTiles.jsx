import { modeTiles } from './summary.js';
import SectionTitle from './SectionTitle.jsx';

const ICONS = { practice: 'book', exam: 'clock', cards: 'cards' };

const PARTS = [
  ['good', 'Good'],
  ['partial', 'Partial'],
  ['wrong', 'Wrong'],
];

export default function ModeTiles({ study, onDelete }) {
  return (
    <section className="stats-tiles" aria-label="Results per mode">
      {modeTiles(study.totals).map(tile => (
        <div key={tile.mode} className="exam-panel stats-tile">
          <SectionTitle icon={ICONS[tile.mode]}>{tile.label}</SectionTitle>
          {tile.total === 0 ? (
            <p className="hint">No answers yet.</p>
          ) : (
            <>
              <p className="stats-percent">{tile.percent}% good</p>
              <div
                className="stats-bar"
                role="img"
                aria-label={`${tile.good} good, ${tile.partial} partial, ${tile.wrong} wrong`}
              >
                {PARTS.map(([key]) => (
                  <span key={key} className={`stats-bar-${key}`} style={{ width: `${tile.widths[key]}%` }} />
                ))}
              </div>
              <ul className="stats-legend">
                {PARTS.map(([key, label]) => (
                  <li key={key}>
                    <span className={`stats-dot stats-bar-${key}`} aria-hidden="true" />
                    {label}: {tile[key]}
                  </li>
                ))}
              </ul>
              <button
                type="button"
                className="button button-text"
                onClick={() =>
                  onDelete(
                    `Delete your ${tile.label} results?`,
                    `All your ${tile.label} results for this exam are deleted. This cannot be undone.`,
                    'Delete',
                    { mode: tile.mode },
                  )
                }
              >
                Delete
              </button>
            </>
          )}
        </div>
      ))}
    </section>
  );
}
