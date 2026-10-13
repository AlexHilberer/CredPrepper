import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import ConfirmDeleteDialog from '../components/admin/ConfirmDeleteDialog.jsx';
import ProviderLogo from '../components/ProviderLogo.jsx';
import RetiredChip from '../components/RetiredChip.jsx';
import Status from '../components/Status.jsx';
import ExportDialog from '../components/ExportDialog.jsx';
import AttemptHistory from '../components/AttemptHistory.jsx';
import ProgressPanel from '../components/ProgressPanel.jsx';
import { loadSession } from '../examSession.js';
import useFetch from '../hooks/useFetch.js';
import ExamAbout from './ExamAbout.jsx';
import { CONTEXT_LABELS, TYPE_LABELS } from '../questionTypes.js';

function ExternalLink({ href, children }) {
  return <a className="external-link" href={href} target="_blank" rel="noopener noreferrer">{children} ↗</a>;
}

export default function ExamLanding() {
  const { providerSlug, examSlug } = useParams();
  const [version, setVersion] = useState(0);
  const [isExportOpen, setIsExportOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data: exam, error, isLoading } = useFetch(() => api.exam(examSlug), [examSlug, version]);
  const questionsUrl = `/${providerSlug}/${examSlug}/questions`;
  const notice = useLocation().state?.notice;

  return (
    <>
      <nav className="breadcrumbs">
        <Link to="/">Providers</Link> / <Link to={`/${providerSlug}`} className="capitalize">{providerSlug}</Link> / {exam?.code ?? examSlug}
      </nav>
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status isLoading={isLoading && !exam} error={error} />
      {exam && (
        <>
          <section className="exam-hero">
            <ProviderLogo provider={exam.provider} />
            <div className="exam-hero-text">
              <div className="exam-hero-meta">
                <span className="exam-code">{exam.code}</span>
                <RetiredChip isRetired={exam.is_retired} />
              </div>
              <h1>{exam.title}</h1>
              <div className="exam-links">
                <Link to={`/${providerSlug}`}>All {exam.provider.name} exams</Link>
                {exam.official_url && <ExternalLink href={exam.official_url}>Official exam page</ExternalLink>}
                {exam.provider.website_url && <ExternalLink href={exam.provider.website_url}>{exam.provider.name} website</ExternalLink>}
              </div>
            </div>
          </section>

          <div className="exam-actions">
            <Link to={questionsUrl} className="button button-primary">Start practicing</Link>
            {exam.status_counts.Verified > 0 && <Link to={`/${providerSlug}/${examSlug}/exam`} className="button button-text">{loadSession(user.id, examSlug) ? 'Resume exam' : 'Start exam'}</Link>}
            <Link to={`/${providerSlug}/${examSlug}/new`} className="button button-text">+ Add a question</Link>
            <button type="button" className="button button-text" onClick={() => setIsExportOpen(true)}>Export PDF</button>
            {user.is_admin && <button type="button" className="button button-text is-danger exam-delete" onClick={() => setIsDeleteOpen(true)}>Delete exam</button>}
          </div>

          <ProgressPanel examSlug={examSlug} questionsUrl={questionsUrl} />
          <AttemptHistory examSlug={examSlug} />

          <div className="exam-columns">
            <ExamAbout exam={exam} onSaved={() => setVersion(current => current + 1)} />

            <section className="exam-panel">
              <h2 className="panel-title">Questions</h2>
              <dl className="stat-list">
                <div><dt>Verified</dt><dd>{exam.status_counts.Verified}</dd></div>
                <div><dt>Unverified</dt><dd>{exam.status_counts.Unverified}</dd></div>
                {Object.entries(exam.type_counts).map(([type, count]) => (
                  <div key={type}><dt>{TYPE_LABELS[type]}</dt><dd>{count}</dd></div>
                ))}
                {exam.contexts.filter(context => context.kind !== 'none' && context.count > 0).map(context => (
                  <div key={context.kind}><dt>{CONTEXT_LABELS[context.kind]}</dt><dd>{context.count}</dd></div>
                ))}
              </dl>
            </section>
          </div>

          {isDeleteOpen && (
            <ConfirmDeleteDialog title={`Delete ${exam.code}?`} confirmText={exam.code} warning="It is hidden for everyone. An admin can restore it on the Admin page, under Deleted." onClose={() => setIsDeleteOpen(false)}
              onConfirm={async () => { await api.deleteExam(examSlug); navigate(`/${providerSlug}`, { state: { notice: `${exam.code} deleted.` } }); }}>
              <p>This hides <strong>{exam.title}</strong> with all {exam.question_count} questions, its areas, case studies and scenarios.</p>
            </ConfirmDeleteDialog>
          )}
          {isExportOpen && <ExportDialog exam={exam} onClose={() => setIsExportOpen(false)} />}
          {exam.areas.length > 0 && (
            <section className="exam-panel">
              <h2 className="panel-title">Areas</h2>
              <ul className="area-list">
                {exam.areas.map(area => (
                  <li key={area.id}>
                    <Link to={`${questionsUrl}?area=${area.id}`}>{area.name || 'No area'}</Link>
                    <span className="area-count">{area.count}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </>
  );
}
