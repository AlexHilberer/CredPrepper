import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Status from '../../shared/ui/Status.jsx';
import useFetch from '../../shared/hooks/useFetch.js';
import { searchExams } from '../../shared/lib/search.js';
import AreaEditor from '../../domain/exam/AreaEditor.jsx';

export default function AreasManager({ onChanged }) {
  const [search, setSearch] = useState('');
  const [exam, setExam] = useState('');
  const [isDirty, setIsDirty] = useState(false);
  const [pendingExam, setPendingExam] = useState(null);
  const exams = useFetch(api.allExams, []);
  const matches = exams.data ? (search.trim() ? searchExams(exams.data, search) : exams.data).slice(0, 200) : [];

  function choose(next) {
    if (isDirty) setPendingExam(next);
    else setExam(next);
  }

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">Exam areas</h2>
        <input
          className="search"
          type="search"
          placeholder="Search exams"
          value={search}
          onChange={event => setSearch(event.target.value)}
          aria-label="Search exams for areas"
        />
        <select value={exam} onChange={event => choose(event.target.value)} aria-label="Exam">
          <option value="">Choose an exam…</option>
          {matches.map(item => (
            <option key={item.slug} value={item.slug}>
              {item.code} · {item.title}
            </option>
          ))}
        </select>
      </div>
      <p className="hint">
        Rename, add, reorder or remove the areas of an exam. Questions without an area are listed under Exam
        maintenance, where they can be fixed one by one.
      </p>
      <Status fetch={exams} />
      {exam && <AreaEditor key={exam} exam={exam} onChanged={onChanged} onDirtyChange={setIsDirty} />}
      {pendingExam !== null && (
        <ConfirmDialog
          title="Discard unsaved changes?"
          message="The areas you edited are not saved. Switching to another exam drops them."
          confirmLabel="Discard changes"
          onConfirm={() => {
            setExam(pendingExam);
            setIsDirty(false);
          }}
          onClose={() => setPendingExam(null)}
        />
      )}
    </section>
  );
}
