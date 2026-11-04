import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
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
  const mine = useMemo(() => (exams.data ?? []).filter(item => item.has_panels && (user.is_admin || user.maintained_exams?.includes(item.slug))), [exams.data, user]);
  const provider = (exams.data ?? []).find(item => item.slug === exam)?.provider;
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
      {!exam && exams.data && mine.length === 0 && <p className="message">None of your exams has case studies or scenarios.</p>}
      <ul className="panel-admin-list">
        {panels.data?.map(panel => (
          <li key={panel.id} className="card panel-admin-item">
            <div className="panel-admin-head">
              <span className="chip">{KIND_LABELS[panel.kind] ?? panel.kind}</span>
              <strong>{panel.title}</strong>
              <span className="hint">{panel.questions} question{panel.questions === 1 ? '' : 's'}</span>
              <button type="button" className="button" onClick={() => setEditing(panel)}><Icon name="edit" />Edit</button>
            </div>
            {panel.question_list.length > 0 && (
              <details className="panel-questions">
                <summary>Questions ({panel.question_list.length})</summary>
                <ul>
                  {panel.question_list.map(question => (
                    <li key={question.id}>
                      <Link to={`/${provider}/${exam}/questions/${question.id}/edit?review=1`} className="panel-question-link"><Icon name="edit" />#{question.number}</Link>
                      <span className={`chip ${question.status === 'Verified' ? 'chip-success' : 'chip-danger'}`}>{question.status}</span>
                      {question.retired && <span className="chip chip-warning">Retired</span>}
                      {question.area && <span className="chip">{question.area}</span>}
                      <span className="panel-question-preview">{question.preview}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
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
