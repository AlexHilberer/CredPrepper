import { useState } from 'react';
import { VERDICT_LABELS, verdictLabel } from '../../domain/check/checks.js';
import useMediaQuery from '../../shared/hooks/useMediaQuery.js';
import { TYPES } from './browse.js';

function CheckGroup({ title, options, selected, onChange }) {
  const toggle = value =>
    onChange(selected.includes(value) ? selected.filter(item => item !== value) : [...selected, value]);
  return (
    <fieldset className="filter-group">
      <legend>{title}</legend>
      {options.map(option => (
        <label key={option.value} className="filter-option">
          <input type="checkbox" checked={selected.includes(option.value)} onChange={() => toggle(option.value)} />
          <span className="filter-label">{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}

/**
 * The extra filters of the Questions tab (areas of the chosen exam, question types, check verdicts) in a
 * disclosure that starts open on wide screens. `counts` (verdict to number) comes from the chosen exam's checks.
 */
export default function BrowseFilters({ areas, selected, onChange, showVerdicts, counts }) {
  const isWide = useMediaQuery('(min-width: 900px)');
  const [isOpen, setIsOpen] = useState(null);
  const open = isOpen ?? isWide;
  const active = Object.values(selected).reduce((sum, values) => sum + values.length, 0);
  return (
    <div className="browse-filters">
      <button
        type="button"
        className={`filter-button ${active ? 'is-active' : ''}`}
        aria-expanded={open}
        onClick={() => setIsOpen(!open)}
      >
        Filters{active ? ` (${active})` : ''}
      </button>
      {open && (
        <div className="browse-filter-groups">
          {areas.length > 0 && (
            <CheckGroup
              title="Areas"
              options={areas.map(area => ({ value: String(area.id), label: area.name || 'No area' }))}
              selected={selected.area}
              onChange={values => onChange('area', values)}
            />
          )}
          <CheckGroup
            title="Question type"
            options={TYPES.map(([value, label]) => ({ value, label }))}
            selected={selected.type}
            onChange={values => onChange('type', values)}
          />
          {showVerdicts && (
            <CheckGroup
              title="Check result"
              options={Object.keys(VERDICT_LABELS).map(value => ({
                value,
                label: counts?.[value] ? `${verdictLabel(value)} (${counts[value]})` : verdictLabel(value),
              }))}
              selected={selected.verdict}
              onChange={values => onChange('verdict', values)}
            />
          )}
        </div>
      )}
    </div>
  );
}
