import { useEffect, useState } from 'react';
import { api } from '../../api.js';
import Status from '../../components/Status.jsx';
import useFetch from '../../hooks/useFetch.js';
import { addRow, isChanged, moveRow, problemWith, questionsLeftWithoutArea, rowsFrom, toBody } from '../../areaDraft.js';
import { searchExams } from '../../search.js';

export default function AreasManager({ onChanged }) {
  const [search, setSearch] = useState('');
  const [exam, setExam] = useState('');
  const [version, setVersion] = useState(0);
  const [rows, setRows] = useState([]);
  const [serial, setSerial] = useState(0);
  const [state, setState] = useState({ isSaving: false, error: null });
  const exams = useFetch(api.allExams, []);
  const summary = useFetch(() => (exam ? api.examAreas(exam) : Promise.resolve(null)), [exam, version]);
  const saved = summary.data?.areas ?? [];
  const matches = exams.data ? (search.trim() ? searchExams(exams.data, search) : exams.data).slice(0, 200) : [];
  const dirty = Boolean(summary.data) && isChanged(saved, rows);
  const problem = problemWith(rows);
  const lost = questionsLeftWithoutArea(saved, rows);

  useEffect(() => { if (summary.data) setRows(rowsFrom(summary.data.areas)); }, [summary.data]);

  const rename = (key, name) => setRows(current => current.map(row => (row.key === key ? { ...row, name } : row)));

  async function save() {
    if (lost && !window.confirm(`${lost} question${lost === 1 ? '' : 's'} will be left without an area. Save anyway?`)) return;
    setState({ isSaving: true, error: null });
    try {
      await api.saveAreas(exam, toBody(rows));
      setState({ isSaving: false, error: null });
      setVersion(current => current + 1);
      onChanged();
    } catch (saveError) {
      setState({ isSaving: false, error: saveError.fields?.areas ?? saveError.message });
    }
  }

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">Exam areas</h2>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exams for areas" />
        <select value={exam} onChange={event => { setExam(event.target.value); setState({ isSaving: false, error: null }); }} aria-label="Exam">
          <option value="">Choose an exam…</option>
          {matches.map(item => <option key={item.slug} value={item.slug}>{item.code} · {item.title}</option>)}
        </select>
      </div>
      <p className="hint">Rename, add, reorder or remove the areas of an exam. Questions without an area are listed under Review, where they can be fixed one by one.</p>
      <Status isLoading={summary.isLoading && Boolean(exam) && !summary.data} error={summary.error} />
      {exam && summary.data && (
        <>
          <ul className="area-edit-list">
            {rows.map((row, index) => (
              <li key={row.key}>
                <input className="editor-input" value={row.name} onChange={event => rename(row.key, event.target.value)} aria-label={`Area ${index + 1} name`} placeholder="Area name" />
                <span className="hint">{row.count} question{row.count === 1 ? '' : 's'}</span>
                <button type="button" className="icon-button" onClick={() => setRows(moveRow(rows, index, -1))} disabled={index === 0} aria-label={`Move ${row.name || 'area'} up`}>↑</button>
                <button type="button" className="icon-button" onClick={() => setRows(moveRow(rows, index, 1))} disabled={index === rows.length - 1} aria-label={`Move ${row.name || 'area'} down`}>↓</button>
                <button type="button" className="card-action is-danger" onClick={() => setRows(rows.filter(item => item.key !== row.key))}>Remove</button>
              </li>
            ))}
          </ul>
          <div>
            <button type="button" className="button button-text" onClick={() => { setRows(addRow(rows, serial)); setSerial(serial + 1); }}>+ Add area</button>
          </div>
          {(dirty || state.error) && (
            <div className="catalog-savebar" role="status">
              <span>{state.error ? <span className="field-error">{[state.error].flat().join(' ')}</span> : problem ?? (lost ? `Unsaved changes · ${lost} question${lost === 1 ? '' : 's'} will lose their area` : 'Unsaved changes')}</span>
              <button type="button" className="button button-text" onClick={() => { setRows(rowsFrom(saved)); setState({ isSaving: false, error: null }); }} disabled={state.isSaving}>Discard</button>
              <button type="button" className="button button-primary" onClick={save} disabled={state.isSaving || Boolean(problem) || !dirty}>{state.isSaving ? 'Saving…' : 'Save areas'}</button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
