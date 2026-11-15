import { useState } from 'react';
import usePopover from '../../shared/hooks/usePopover.js';
import CheckGroup from '../../shared/ui/CheckGroup.jsx';
import { searchExams } from '../../shared/lib/search.js';

const MAX_CODE_LENGTH = 12;

// Some providers use long slugs as codes that repeat the title.
const hasShortCode = exam => exam.code.length <= MAX_CODE_LENGTH;

function summarize(exams, selected) {
  if (selected.length === 0) return 'No exams selected';
  const codes = selected
    .map(slug => exams.find(exam => exam.slug === slug))
    .map((exam, index) => (exam ? (hasShortCode(exam) ? exam.code : exam.title) : selected[index]));
  return codes.length <= 3 ? codes.join(', ') : `${codes.slice(0, 2).join(', ')} +${codes.length - 2} more`;
}

function groupByProvider(exams) {
  const groups = new Map();
  for (const exam of exams) groups.set(exam.provider_name, [...(groups.get(exam.provider_name) ?? []), exam]);
  return [...groups].sort(([first], [second]) => first.localeCompare(second));
}

export default function MaintainedExamsField({ exams, selected, onChange, label }) {
  const { isOpen, toggle: togglePanel, container } = usePopover();
  const [search, setSearch] = useState('');
  const visible = search.trim() ? searchExams(exams, search) : exams;

  return (
    <div className="filter-menu exam-picker" ref={container}>
      <button
        type="button"
        className={`filter-button ${selected.length ? 'is-active' : ''}`}
        onClick={togglePanel}
        aria-expanded={isOpen}
        aria-haspopup="true"
        aria-label={label}
      >
        <span className="exam-picker-summary">{summarize(exams, selected)}</span>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M7 10l5 5 5-5z" />
        </svg>
      </button>
      {isOpen && (
        <div className="filter-panel exam-picker-panel">
          <input
            className="editor-input"
            type="search"
            value={search}
            onChange={event => setSearch(event.target.value)}
            placeholder="Search exams"
            aria-label="Search exams to maintain"
            autoFocus
          />
          <div className="exam-picker-list">
            {groupByProvider(visible).map(([provider, providerExams]) => (
              <CheckGroup
                key={provider}
                title={provider}
                options={providerExams.map(exam => ({
                  value: exam.slug,
                  label: (
                    <>
                      {hasShortCode(exam) && (
                        <>
                          <span className="exam-code">{exam.code}</span>{' '}
                        </>
                      )}
                      {exam.title}
                    </>
                  ),
                }))}
                selected={selected}
                onChange={onChange}
              />
            ))}
            {visible.length === 0 && <p className="hint">No exams match “{search}”.</p>}
          </div>
        </div>
      )}
    </div>
  );
}
