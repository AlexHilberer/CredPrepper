import { useEffect, useState } from 'react';
import { initialOpenKeys } from '../levels.js';
import ExamCard from './ExamCard.jsx';

function readRemembered(storageKey) {
  try {
    return JSON.parse(localStorage.getItem(storageKey));
  } catch {
    return null;
  }
}

/** One accordion per level group, all open at first; groups the user closes stay closed next time, and all open while searching. */
export default function LevelAccordions({ groups, providerSlug, isSearching }) {
  const storageKey = `levels-closed:${providerSlug}`;
  const [open, setOpen] = useState(() => initialOpenKeys(groups, readRemembered(storageKey), isSearching));
  const openKeys = isSearching ? groups.map(group => group.key) : open;

  useEffect(() => {
    if (isSearching) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify(groups.map(group => group.key).filter(key => !open.includes(key))));
    } catch {
      // The choice is only a convenience; without storage it simply is not remembered.
    }
  }, [open, isSearching, storageKey, groups]);

  const toggle = key => setOpen(current => (current.includes(key) ? current.filter(item => item !== key) : [...current, key]));

  return (
    <div className="level-accordions">
      {groups.map(group => {
        const isOpen = openKeys.includes(group.key);
        const panelId = `level-${providerSlug}-${group.key.replace(/\W+/g, '-')}`;
        return (
          <section key={group.key} className={`level-group ${group.key === 'retired' ? 'is-retired' : ''}`}>
            <h2 className="level-heading">
              <button type="button" className="level-toggle" aria-expanded={isOpen} aria-controls={panelId} onClick={() => !isSearching && toggle(group.key)}>
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l8 7-8 7z" /></svg>
                <span className="level-name">{group.label}</span>
                <span className="level-count">{group.exams.length}</span>
              </button>
            </h2>
            {isOpen && (
              <div id={panelId} className="card-grid">
                {group.exams.map(exam => <ExamCard key={exam.slug} exam={exam} providerSlug={providerSlug} />)}
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}
