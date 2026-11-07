import { isSelected, toggleOption } from './filters.js';
import { knownSelection, summarize } from './filterGroups.js';
import usePopover from '../../shared/hooks/usePopover.js';

export default function FilterMenu({ groups, selected, onChange }) {
  const { isOpen, toggle, container } = usePopover();
  const known = knownSelection(groups, selected);
  const activeCount = groups.filter(group => known[group.key].length > 0).length;

  return (
    <div className="field filter-menu" ref={container}>
      Filter
      <button
        type="button"
        className={`filter-button ${activeCount ? 'is-active' : ''}`}
        onClick={toggle}
        aria-expanded={isOpen}
        aria-haspopup="true"
      >
        {summarize(groups, selected)}
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M7 10l5 5 5-5z" />
        </svg>
      </button>
      {isOpen && (
        <div className="filter-panel">
          {groups.map(group => {
            const allValues = group.options.map(option => option.value);
            const groupSelection = known[group.key];
            return (
              <fieldset key={group.key} className="filter-group">
                <legend>
                  {group.title}
                  {groupSelection.length > 0 && (
                    <button type="button" className="link-button" onClick={() => onChange(group.key, [])}>
                      Select all
                    </button>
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
