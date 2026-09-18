import { useEffect, useState } from 'react';
import { api } from '../../api.js';
import { useAuth } from '../../auth.jsx';
import { FieldError } from '../../components/editor/FormBits.jsx';
import Status from '../../components/Status.jsx';
import useFetch from '../../hooks/useFetch.js';
import { searchExams } from '../../search.js';

const ROLES = ['user', 'maintainer', 'admin'];

function ExamPicker({ exams, selected, onChange }) {
  const [search, setSearch] = useState('');
  const matches = search.trim() ? searchExams(exams, search).slice(0, 8) : [];
  return (
    <div className="exam-picker">
      <div className="picked">
        {selected.map(slug => (
          <span key={slug} className="picked-exam">
            {exams.find(exam => exam.slug === slug)?.code ?? slug}
            <button type="button" onClick={() => onChange(selected.filter(item => item !== slug))} aria-label={`Remove ${slug}`}>×</button>
          </span>
        ))}
        {selected.length === 0 && <span className="hint">no exams yet</span>}
      </div>
      <input className="editor-input" value={search} onChange={event => setSearch(event.target.value)} placeholder="add an exam, e.g. az 104" aria-label="Search exams to maintain" />
      {matches.length > 0 && (
        <ul className="picker-results">
          {matches.map(exam => (
            <li key={exam.slug}>
              <button type="button" disabled={selected.includes(exam.slug)} onClick={() => { onChange([...selected, exam.slug]); setSearch(''); }}>
                <span className="exam-code">{exam.code}</span> {exam.title}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function UserRow({ user, exams, isSelf }) {
  const [draft, setDraft] = useState({ role: user.role, maintained_exams: user.maintained_exams });
  const [state, setState] = useState({ error: null, isSaved: false, isSaving: false });
  const isChanged = draft.role !== user.role || draft.maintained_exams.join() !== user.maintained_exams.join();
  useEffect(() => setState(current => ({ ...current, isSaved: false })), [draft]);

  async function save() {
    setState({ error: null, isSaved: false, isSaving: true });
    try {
      Object.assign(user, await api.updateUser(user.id, draft));
      setState({ error: null, isSaved: true, isSaving: false });
    } catch (saveError) {
      setState({ error: saveError.message, isSaved: false, isSaving: false });
    }
  }

  return (
    <tr>
      <td className="user-name">{user.username}{isSelf && <span className="you-tag"> (you)</span>}</td>
      <td>
        <select value={draft.role} onChange={event => setDraft({ ...draft, role: event.target.value })} disabled={isSelf} aria-label={`Role of ${user.username}`}>
          {ROLES.map(role => <option key={role} value={role}>{role}</option>)}
        </select>
      </td>
      <td>
        {draft.role === 'maintainer'
          ? <ExamPicker exams={exams} selected={draft.maintained_exams} onChange={slugs => setDraft({ ...draft, maintained_exams: slugs })} />
          : <span className="hint">{draft.role === 'admin' ? 'maintains every exam' : 'can add questions'}</span>}
        <FieldError message={state.error} />
      </td>
      <td>
        <button type="button" className="button button-text" onClick={save} disabled={!isChanged || state.isSaving}>{state.isSaving ? 'saving…' : state.isSaved ? 'saved ✓' : 'save'}</button>
      </td>
    </tr>
  );
}

export default function UsersTable({ examsVersion }) {
  const { user: currentUser } = useAuth();
  const users = useFetch(api.users, []);
  const exams = useFetch(api.allExams, [examsVersion]);
  return (
    <fieldset className="editor-section panel-users">
      <legend>users</legend>
      <Status isLoading={(users.isLoading || exams.isLoading) && !users.data} error={users.error ?? exams.error} />
      {users.data && exams.data && (
        <table className="users-table">
          <thead><tr><th>user</th><th>role</th><th>maintains</th><th /></tr></thead>
          <tbody>
            {users.data.map(user => <UserRow key={user.id} user={user} exams={exams.data} isSelf={user.username === currentUser.username} />)}
          </tbody>
        </table>
      )}
    </fieldset>
  );
}
