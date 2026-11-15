import { useState } from 'react';
import { searchExams } from '../../shared/lib/search.js';

/** A search box that narrows a select of exams (`exams`: slug, code, title); the chosen slug goes to `onChange`. */
export default function ExamPicker({
  exams,
  exam,
  onChange,
  searchLabel = 'Search exams',
  emptyLabel = 'Choose an exam…',
}) {
  const [search, setSearch] = useState('');
  const matches = (search.trim() ? searchExams(exams, search) : exams).slice(0, 200);
  return (
    <>
      <input
        className="search"
        type="search"
        placeholder="Search exams"
        value={search}
        onChange={event => setSearch(event.target.value)}
        aria-label={searchLabel}
      />
      <label className="field">
        Exam
        <select value={exam} onChange={event => onChange(event.target.value)}>
          <option value="">{emptyLabel}</option>
          {matches.map(item => (
            <option key={item.slug} value={item.slug}>
              {item.code} · {item.title}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
