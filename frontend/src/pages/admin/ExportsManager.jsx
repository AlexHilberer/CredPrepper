import { useEffect, useState } from 'react';
import { api } from '../../api.js';
import Status from '../../components/Status.jsx';
import { countStates, describeTime, placementNotes, STATE_LABELS } from '../../exportOptions.js';
import useFetch from '../../hooks/useFetch.js';
import { searchExams } from '../../search.js';

const CHIP = { ready: 'success', failed: 'danger', outdated: 'primary' };
const POLL_MS = 8000;
const CONTENT_LABELS = { questions: 'Questions only', solutions: 'With solutions', explained: 'With explanations' };

function Summary({ variants }) {
  const counts = countStates(variants);
  const parts = ['outdated', 'missing', 'failed', 'building'].filter(state => counts[state]);
  return parts.length === 0
    ? <span className="chip chip-success">All up to date</span>
    : parts.map(state => <span key={state} className={`chip chip-${CHIP[state] ?? 'muted'}`}>{counts[state]} {STATE_LABELS[state].toLowerCase()}</span>);
}

function ExamExports({ exam, onRebuild, onBuildOne }) {
  return (
    <details className="catalog-provider">
      <summary>
        <span className="catalog-provider-name"><span className="exam-code">{exam.code}</span> <span className="catalog-title">{exam.title}</span></span>
        <Summary variants={exam.variants} />
        <span className="catalog-actions">
          <button type="button" className="card-action" onClick={event => { event.preventDefault(); onRebuild({ mode: 'outdated', exam: exam.slug }); }}>Build outdated</button>
          <button type="button" className="card-action" onClick={event => { event.preventDefault(); onRebuild({ mode: 'all', exam: exam.slug }); }}>Rebuild all</button>
        </span>
      </summary>
      <table className="data-table">
        <thead><tr><th>PDF</th><th>Status</th><th>Built</th><th /></tr></thead>
        <tbody>
          {exam.variants.map(variant => (
            <tr key={variant.key}>
              <td>{CONTENT_LABELS[variant.content]} <span className="hint">{placementNotes(variant).join(' · ')}</span></td>
              <td><span className={`chip chip-${CHIP[variant.state] ?? 'muted'}`}>{STATE_LABELS[variant.state]}</span></td>
              <td>{describeTime(variant.generated_at)}</td>
              <td className="catalog-actions">
                {variant.state !== 'building' && <button type="button" className="card-action" onClick={() => onBuildOne(exam.slug, variant.key)}>{variant.url ? 'Rebuild' : 'Build'}</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

export default function ExportsManager() {
  const [version, setVersion] = useState(0);
  const [search, setSearch] = useState('');
  const [message, setMessage] = useState(null);
  const exams = useFetch(api.adminExports, [version]);
  const rows = exams.data ?? [];
  const counts = countStates(rows.flatMap(exam => exam.variants));
  const toBuild = counts.outdated + counts.missing + counts.failed;
  const visible = search.trim() ? searchExams(rows.map(exam => ({ ...exam, provider_name: exam.provider })), search) : rows;

  useEffect(() => {
    if (!counts.building) return undefined;
    const timer = setTimeout(() => setVersion(current => current + 1), POLL_MS);
    return () => clearTimeout(timer);
  }, [counts.building, version]);

  async function refresh(body, confirmation) {
    if (confirmation && !window.confirm(confirmation)) return;
    const result = await api.refreshExports(body);
    setMessage(`${result.queued} PDF${result.queued === 1 ? '' : 's'} queued.`);
    setVersion(current => current + 1);
  }

  async function buildOne(slug, key) {
    await api.buildExport(slug, key);
    setVersion(current => current + 1);
  }

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">PDF exports</h2>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exports" />
        <button type="button" className="button button-primary" onClick={() => refresh({ mode: 'outdated' })} disabled={!toBuild}>Build {toBuild || 'nothing'} outdated</button>
        <button type="button" className="button button-text" onClick={() => refresh({ mode: 'all' }, `Rebuild all ${rows.reduce((total, exam) => total + exam.variants.length, 0)} PDFs? This keeps the worker busy for hours.`)}>Rebuild everything</button>
      </div>
      <p className="hint">
        Everything is rebuilt every Sunday. A PDF turns outdated when a question of its exam is added, edited, verified or deleted.
        {' '}{counts.outdated} outdated, {counts.missing} not built, {counts.failed} failed, {counts.building} building. {message}
      </p>
      <Status isLoading={exams.isLoading && !exams.data} error={exams.error} />
      {exams.data && visible.map(exam => <ExamExports key={exam.slug} exam={exam} onRebuild={refresh} onBuildOne={buildOne} />)}
    </section>
  );
}
