import { useEffect, useRef, useState } from 'react';
import { searchExams } from '../../search.js';

const MAX_CODE_LENGTH = 12;

// Some providers use long slugs as codes that repeat the title.
const hasShortCode = exam => exam.code.length <= MAX_CODE_LENGTH;

function summarize(exams, selected) {
  if (selected.length === 0) return 'No exams selected';
  const codes = selected.map(slug => exams.find(exam => exam.slug === slug)).map((exam, index) => (exam ? (hasShortCode(exam) ? exam.code : exam.title) : selected[index]));
  return codes.length <= 3 ? codes.join(', ') : `${codes.slice(0, 2).join(', ')} +${codes.length - 2} more`;
}

function groupByProvider(exams) {
  const groups = new Map();
  for (const exam of exams) groups.set(exam.provider_name, [...(groups.get(exam.provider_name) ?? []), exam]);
  return [...groups].sort(([first], [second]) => first.localeCompare(second));
}

export default function ExamPicker({ exams, selected, onChange, label }) {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState('');
  const container = useRef(null);
  const visible = search.trim() ? searchExams(exams, search) : exams;
  const toggle = slug => onChange(selected.includes(slug) ? selected.filter(item => item !== slug) : [...selected, slug]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const closeOnOutsideClick = event => !container.current.contains(event.target) && setIsOpen(false);
    const closeOnEscape = event => event.key === 'Escape' && setIsOpen(false);
    document.addEventListener('mousedown', closeOnOutsideClick);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('mousedown', closeOnOutsideClick);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [isOpen]);

  return (
    <div className="filter-menu exam-picker" ref={container}>
      <button type="button" className={`filter-button ${selected.length ? 'is-active' : ''}`} onClick={() => setIsOpen(!isOpen)} aria-expanded={isOpen} aria-label={label}>
        {summarize(exams, selected)}
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5z" /></svg>
      </button>
      {isOpen && (
        <div className="filter-panel exam-picker-panel">
          <input className="editor-input" type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search exams" aria-label="Search exams to maintain" autoFocus />
          <div className="exam-picker-list">
            {groupByProvider(visible).map(([provider, providerExams]) => (
              <fieldset key={provider} className="filter-group">
                <legend>{provider}</legend>
                {providerExams.map(exam => (
                  <label key={exam.slug} className="filter-option">
                    <input type="checkbox" checked={selected.includes(exam.slug)} onChange={() => toggle(exam.slug)} />
                    <span className="filter-label">{hasShortCode(exam) && <><span className="exam-code">{exam.code}</span> </>}{exam.title}</span>
                  </label>
                ))}
              </fieldset>
            ))}
            {visible.length === 0 && <p className="hint">No exams match “{search}”.</p>}
          </div>
        </div>
      )}
    </div>
  );
}
