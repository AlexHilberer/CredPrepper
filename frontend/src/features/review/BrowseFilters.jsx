import { VERDICT_LABELS, verdictLabel } from '../../domain/check/checks.js';
import SearchSelect from '../../shared/ui/SearchSelect.jsx';
import { TYPES } from './browse.js';

/** One labelled filter of the panel. */
export function FilterField({ label, children }) {
  return (
    <div className="filter-field">
      <span className="filter-field-label">{label}</span>
      {children}
    </div>
  );
}

/**
 * The filters of the Questions tab, each one a search and checkbox menu that starts as "All": areas of the chosen
 * exam, question types and check results (`counts` maps a verdict to the chosen exam's number).
 */
export default function BrowseFilters({ areas, selected, onChange, showVerdicts, counts }) {
  return (
    <>
      {areas.length > 0 && (
        <FilterField label="Areas">
          <SearchSelect
            label="Areas"
            showLabel={false}
            summaryUnit="areas"
            multiple
            options={areas.map(area => ({ value: String(area.id), label: area.name || 'No area', count: area.count }))}
            value={selected.area}
            onChange={values => onChange('area', values)}
          />
        </FilterField>
      )}
      <FilterField label="Question type">
        <SearchSelect
          label="Question type"
          showLabel={false}
          summaryUnit="types"
          multiple
          options={TYPES.map(([value, label]) => ({ value, label }))}
          value={selected.type}
          onChange={values => onChange('type', values)}
        />
      </FilterField>
      {showVerdicts && (
        <FilterField label="Check result">
          <SearchSelect
            label="Check result"
            showLabel={false}
            summaryUnit="results"
            multiple
            options={Object.keys(VERDICT_LABELS).map(value => ({
              value,
              label: verdictLabel(value),
              count: counts?.[value] || undefined,
            }))}
            value={selected.verdict}
            onChange={values => onChange('verdict', values)}
          />
        </FilterField>
      )}
    </>
  );
}
