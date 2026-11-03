import { useMemo, useState } from 'react';
import { api } from '../../api.js';
import { useAuth } from '../../auth.jsx';
import useFetch from '../../hooks/useFetch.js';
import { searchExams } from '../../search.js';
import RichText from '../RichText.jsx';
import Status from '../Status.jsx';
import PanelEditDialog from './PanelEditDialog.jsx';
import Icon from '../Icon.jsx';

const KIND_LABELS = { case_study: 'Case study', scenario: 'Scenario' };

/** Every case study and scenario of the exams the person maintains (admins: all exams), to read and correct; the questions that use one stay linked. */
export default function PanelsManager({ exam, onExamChange }) {
  const { user } = useAuth();
  const [search, setSearch] = useState('');
  const [editing, setEditing] = useState(null);
  const exams = useFetch(api.allExams, []);
  const panels = useFetch(() => (exam ? api.examPanels(exam) : Promise.resolve([])), [exam]);
  const mine = useMemo(() => (exams.data ?? []).filter(item => user.is_admin || user.maintained_exams?.includes(item.slug)), [exams.data, user]);
  const matches = (search.trim() ? searchExams(mine, search) : mine).slice(0, 200);

  return (
    <section className="panels-manager">
      <div className="toolbar">
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exams for case studies" />
        <label className="field">
          Exam
          <select value={exam} onChange={event => onExamChange(event.target.value)}>
            <option value="">Choose an exam…</option>
            {matches.map(item => <option key={item.slug} value={item.slug}>{item.code} · {item.title}</option>)}
          </select>
        </label>
      </div>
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
              <button type="button" className="button" onClick={() => setEditing(panel)}><Icon name="edit" />Edit</button>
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
