import { useState } from 'react';
import { api } from '../../api.js';
import RichText from '../../components/RichText.jsx';
import Status from '../../components/Status.jsx';
import useFetch from '../../hooks/useFetch.js';
import { searchExams } from '../../search.js';
import PanelEditDialog from './PanelEditDialog.jsx';

const KIND_LABELS = { case_study: 'Case study', scenario: 'Scenario' };

/** Admin → Cases & scenarios: every case study and scenario of an exam, to read and correct. */
export default function PanelsManager() {
  const [search, setSearch] = useState('');
  const [exam, setExam] = useState('');
  const [editing, setEditing] = useState(null);
  const exams = useFetch(api.allExams, []);
  const panels = useFetch(() => (exam ? api.examPanels(exam) : Promise.resolve([])), [exam]);
  const matches = exams.data ? (search.trim() ? searchExams(exams.data, search) : exams.data).slice(0, 200) : [];

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">Case studies and scenarios</h2>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exams for case studies" />
        <select value={exam} onChange={event => setExam(event.target.value)} aria-label="Exam">
          <option value="">Choose an exam…</option>
          {matches.map(item => <option key={item.slug} value={item.slug}>{item.code} · {item.title}</option>)}
        </select>
      </div>
      <p className="hint">Correct the title or text of a case study or scenario. The questions that use it stay linked to it.</p>
      <Status fetch={exams} />
      {exam && <Status fetch={panels} />}
      {exam && panels.data?.length === 0 && <p className="message">This exam has no case studies or scenarios.</p>}
      <ul className="panel-admin-list">
        {panels.data?.map(panel => (
          <li key={panel.id} className="card panel-admin-item">
            <div className="panel-admin-head">
              <span className="chip">{KIND_LABELS[panel.kind] ?? panel.kind}</span>
              <strong>{panel.title}</strong>
              <span className="hint">{panel.questions} question{panel.questions === 1 ? '' : 's'}</span>
              <button type="button" className="button" onClick={() => setEditing(panel)}>Edit</button>
            </div>
            <details>
              <summary>Show the text</summary>
              <RichText markdown={panel.is_html ? undefined : panel.text} html={panel.is_html ? panel.text : undefined} className="context-body" />
            </details>
          </li>
        ))}
      </ul>
      {editing && <PanelEditDialog exam={exam} panel={editing} onSaved={panels.reload} onClose={() => setEditing(null)} />}
    </section>
  );
}
