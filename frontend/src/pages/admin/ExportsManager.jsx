import { useEffect, useState } from 'react';
import { api } from '../../api.js';
import Status from '../../components/Status.jsx';
import { describeTime, STATE_LABELS } from '../../exportOptions.js';
import useFetch from '../../hooks/useFetch.js';
import { searchExams } from '../../search.js';

const CHIP = { ready: 'success', failed: 'danger' };
const POLL_MS = 8000;

function VariantCell({ variant }) {
  return (
    <td title={variant.generated_at ? `Built ${describeTime(variant.generated_at)}` : ''}>
      <span className={`chip chip-${CHIP[variant.state] ?? 'muted'}`}>{STATE_LABELS[variant.state]}</span>
    </td>
  );
}

export default function ExportsManager() {
  const [version, setVersion] = useState(0);
  const [search, setSearch] = useState('');
  const [message, setMessage] = useState(null);
  const exams = useFetch(api.adminExports, [version]);
  const rows = exams.data ?? [];
  const pending = rows.reduce((total, exam) => total + exam.variants.filter(variant => variant.state === 'building').length, 0);
  const outdated = rows.reduce((total, exam) => total + exam.variants.filter(variant => ['missing', 'outdated', 'failed'].includes(variant.state)).length, 0);
  const visible = search.trim() ? searchExams(rows.map(exam => ({ ...exam, provider_name: exam.provider })), search) : rows;

  useEffect(() => {
    if (!pending) return undefined;
    const timer = setTimeout(() => setVersion(current => current + 1), POLL_MS);
    return () => clearTimeout(timer);
  }, [pending, version]);

  async function refresh(body, confirmation) {
    if (confirmation && !window.confirm(confirmation)) return;
    const result = await api.refreshExports(body);
    setMessage(`${result.queued} PDF${result.queued === 1 ? '' : 's'} queued.`);
    setVersion(current => current + 1);
  }

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">PDF exports</h2>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exports" />
        <button type="button" className="button button-primary" onClick={() => refresh({ mode: 'outdated' })} disabled={!outdated}>Build {outdated || 'nothing'} outdated</button>
        <button type="button" className="button button-text" onClick={() => refresh({ mode: 'all' }, `Rebuild all ${rows.length * 3} standard PDFs? This keeps the worker busy for hours.`)}>Rebuild everything</button>
      </div>
      <p className="hint">Standard PDFs are rebuilt every night for exams that changed. {pending ? `${pending} building now.` : 'Nothing is building.'} {message}</p>
      <Status isLoading={exams.isLoading && !exams.data} error={exams.error} />
      {exams.data && (
        <table className="data-table">
          <thead><tr><th>Exam</th><th>Questions only</th><th>With solutions</th><th>With explanations</th><th /></tr></thead>
          <tbody>
            {visible.map(exam => (
              <tr key={exam.slug}>
                <td><span className="exam-code">{exam.code}</span> <span className="catalog-title">{exam.title}</span></td>
                {exam.variants.map(variant => <VariantCell key={variant.id} variant={variant} />)}
                <td className="catalog-actions"><button type="button" className="card-action" onClick={() => refresh({ mode: 'all', exam: exam.slug })}>Rebuild</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
