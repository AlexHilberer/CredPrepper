import { useEffect, useRef, useState } from 'react';
import { isSelected, toggleOption } from '../filters.js';

function summarize(groups, selected) {
  const parts = groups
    .filter(group => selected[group.key].length > 0)
    .map(group => {
      const values = selected[group.key];
      return values.length === 1 ? group.options.find(option => option.value === values[0]).label : `${values.length} ${group.unit}`;
    });
  return parts.length ? parts.join(' · ') : 'All questions';
}

export default function FilterMenu({ groups, selected, onChange }) {
  const [isOpen, setIsOpen] = useState(false);
  const menu = useRef(null);
  const activeCount = groups.filter(group => selected[group.key].length > 0).length;

  useEffect(() => {
    if (!isOpen) return undefined;
    const closeOnOutsideClick = event => !menu.current.contains(event.target) && setIsOpen(false);
    const closeOnEscape = event => event.key === 'Escape' && setIsOpen(false);
    document.addEventListener('mousedown', closeOnOutsideClick);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('mousedown', closeOnOutsideClick);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [isOpen]);

  return (
    <div className="field filter-menu" ref={menu}>
      Filter
      <button type="button" className={`filter-button ${activeCount ? 'is-active' : ''}`} onClick={() => setIsOpen(!isOpen)} aria-expanded={isOpen}>
        {summarize(groups, selected)}
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5z" /></svg>
      </button>
      {isOpen && (
        <div className="filter-panel">
          {groups.map(group => {
            const allValues = group.options.map(option => option.value);
            const groupSelection = selected[group.key];
            return (
              <fieldset key={group.key} className="filter-group">
                <legend>
                  {group.title}
                  {groupSelection.length > 0 && (
                    <button type="button" className="link-button" onClick={() => onChange(group.key, [])}>Select all</button>
                  )}
                </legend>
                {group.options.map(option => (
                  <label key={option.value} className="filter-option">
                    <input
                      type="checkbox"
                      checked={isSelected(groupSelection, option.value)}
                      onChange={() => onChange(group.key, toggleOption(groupSelection, option.value, allValues))}
                    />
                    <span className="filter-label">{option.label}</span>
                    <span className="filter-count">{option.count}</span>
                  </label>
                ))}
              </fieldset>
            );
          })}
        </div>
      )}
    </div>
  );
}
