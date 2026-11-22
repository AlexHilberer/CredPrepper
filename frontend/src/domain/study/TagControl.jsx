import { useState } from 'react';
import usePopover from '../../shared/hooks/usePopover.js';
import Icon from '../../shared/ui/Icon.jsx';

/**
 * The person's own tags and difficult mark on a question: a star to mark it, its tags as chips and (with
 * `canTag`) a picker to add and remove tags. `study` comes from `useStudy().forQuestion(number)`.
 */
export default function TagControl({ study, canTag = true }) {
  const { isOpen, toggle, container } = usePopover();
  const [draft, setDraft] = useState('');
  const options = [...new Set([...study.allTags, ...study.tags])];

  function toggleTag(name) {
    const has = study.tags.includes(name);
    study.onChange(has ? study.tags.filter(tag => tag !== name) : [...study.tags, name]);
  }

  function addDraft(event) {
    event.preventDefault();
    const name = draft.trim();
    if (!name) return;
    const known = options.find(option => option.toLowerCase() === name.toLowerCase()) ?? name;
    if (!study.tags.includes(known)) study.onChange([...study.tags, known]);
    setDraft('');
  }

  return (
    <span className="tag-control">
      <button
        type="button"
        className={`card-action star-button ${study.isMarked ? 'is-on' : ''}`}
        aria-pressed={study.isMarked}
        title="Mark this question as difficult for you"
        onClick={() => study.onChange(study.tags, !study.isMarked)}
      >
        <Icon name="star" />
        {study.isMarked ? 'Difficult' : 'Mark difficult'}
      </button>
      {canTag &&
        study.tags.map(tag => (
          <span key={tag} className="chip chip-tag" title="Your tag">
            {tag}
          </span>
        ))}
      {canTag && (
        <span className="tag-picker" ref={container}>
          <button type="button" className="card-action" onClick={toggle} aria-expanded={isOpen} aria-haspopup="true">
            <Icon name="tag" />
            {study.tags.length ? 'Tags' : 'Add tag'}
          </button>
          {isOpen && (
            <div className="tag-panel">
              {options.map(name => (
                <label key={name} className="filter-option">
                  <input type="checkbox" checked={study.tags.includes(name)} onChange={() => toggleTag(name)} />
                  <span className="filter-label">{name}</span>
                </label>
              ))}
              <form className="tag-new" onSubmit={addDraft}>
                <input
                  type="text"
                  value={draft}
                  maxLength={30}
                  placeholder="New tag"
                  aria-label="New tag"
                  onChange={event => setDraft(event.target.value)}
                />
                <button type="submit" className="button" disabled={!draft.trim()}>
                  Add
                </button>
              </form>
            </div>
          )}
        </span>
      )}
    </span>
  );
}
