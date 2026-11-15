import { useState } from 'react';
import { VERDICT_LABELS, verdictLabel } from '../../domain/check/checks.js';
import CheckGroup from '../../shared/ui/CheckGroup.jsx';
import useMediaQuery from '../../shared/hooks/useMediaQuery.js';
import HelpTip from '../../shared/ui/HelpTip.jsx';
import { TYPES } from './browse.js';
import { REVIEW_HELP } from './reviewHelp.js';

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
      <HelpTip label="filters">{REVIEW_HELP.filters}</HelpTip>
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
