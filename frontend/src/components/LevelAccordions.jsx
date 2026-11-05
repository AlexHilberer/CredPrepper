import { useState } from 'react';
import { initialOpenKeys, withChoice } from '../levels.js';
import ExamCard from './ExamCard.jsx';

function readRemembered(storageKey) {
  try {
    return JSON.parse(localStorage.getItem(storageKey));
  } catch {
    return null;
  }
}

/**
 * One accordion per level group, all open at first except Retired; what the person opens or closes
 * is remembered, and all open while searching.
 */
export default function LevelAccordions({ groups, providerSlug, isSearching }) {
  const storageKey = `levels:${providerSlug}`;
  const [choices, setChoices] = useState(() => readRemembered(storageKey));
  const openKeys = initialOpenKeys(groups, choices, isSearching);

  function toggle(key) {
    const next = withChoice(choices, key, !openKeys.includes(key));
    setChoices(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
    } catch {
      // The choice is only a convenience; without storage it simply is not remembered.
    }
  }

  return (
    <div>
      {groups.map(group => {
        const isOpen = openKeys.includes(group.key);
        const panelId = `level-${providerSlug}-${group.key.replace(/\W+/g, '-')}`;
        return (
          <section key={group.key} className={`level-group ${group.key === 'retired' ? 'is-retired' : ''}`}>
            <h2 className="level-heading">
              <button
                type="button"
                className="level-toggle"
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => !isSearching && toggle(group.key)}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M8 5l8 7-8 7z" />
                </svg>
                <span className="level-name">{group.label}</span>
                <span className="level-count">{group.exams.length}</span>
              </button>
            </h2>
            {isOpen && (
              <div id={panelId} className="card-grid">
                {group.exams.map(exam => (
                  <ExamCard key={exam.slug} exam={exam} providerSlug={providerSlug} />
                ))}
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}
