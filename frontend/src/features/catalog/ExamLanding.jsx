import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import Breadcrumbs from '../../shared/ui/Breadcrumbs.jsx';
import ConfirmDeleteDialog from '../../domain/exam/ConfirmDeleteDialog.jsx';
import ProviderLogo from './ProviderLogo.jsx';
import RetiredChip from './RetiredChip.jsx';
import Status from '../../shared/ui/Status.jsx';
import ExportDialog from '../../domain/exam/ExportDialog.jsx';
import AttemptHistory from './AttemptHistory.jsx';
import ProgressPanel from './ProgressPanel.jsx';
import { continueUrl } from './progress.js';
import PinButton from '../../domain/exam/PinButton.jsx';
import { loadSession } from '../../domain/exam/examSession.js';
import useFetch from '../../shared/hooks/useFetch.js';
import ExamAbout from './ExamAbout.jsx';
import { CONTEXT_LABELS, TYPE_LABELS } from '../../domain/question/questionTypes.js';
import Icon from '../../shared/ui/Icon.jsx';

function ExternalLink({ href, children }) {
  return (
    <a className="external-link" href={href} target="_blank" rel="noopener noreferrer">
      {children} ↗
    </a>
  );
}

export default function ExamLanding() {
  const { providerSlug, examSlug } = useParams();
  const [isExportOpen, setIsExportOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();
  const examFetch = useFetch(() => api.exam(examSlug), [examSlug]);
  const exam = examFetch.data;
  const questionsUrl = `/${providerSlug}/${examSlug}/questions`;
  const notice = useLocation().state?.notice;
  const { preferences } = user;
  const progress = useFetch(
    () => api.progress(examSlug, { size: preferences.page_size, verifiedOnly: preferences.verified_only }),
    [examSlug],
  );
  const hasProgress = Boolean(progress.data?.enabled && progress.data.answered > 0);

  return (
    <>
      <Breadcrumbs providerSlug={providerSlug} examSlug={examSlug} examCode={exam?.code} />
      {notice && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}
      <Status fetch={examFetch} />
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
                {exam.provider.website_url && (
                  <ExternalLink href={exam.provider.website_url}>{exam.provider.name} website</ExternalLink>
                )}
              </div>
            </div>
          </section>

          <div className="exam-actions">
            <Link
              to={hasProgress ? continueUrl(questionsUrl, progress.data) : questionsUrl}
              className="button button-primary"
            >
              <>
                <Icon name="arrow-right" />
                {hasProgress ? 'Continue practicing' : 'Start practicing'}
              </>
            </Link>
            {exam.status_counts.Verified > 0 && (
              <Link to={`/${providerSlug}/${examSlug}/exam`} className="button button-text">
                {loadSession(user.id, examSlug) ? 'Resume exam' : 'Start exam'}
              </Link>
            )}
            <Link to={`/${providerSlug}/${examSlug}/new`} className="button button-text">
              <Icon name="plus" />
              Add a question
            </Link>
            <PinButton examSlug={examSlug} />
            <button type="button" className="button button-text" onClick={() => setIsExportOpen(true)}>
              <Icon name="download" />
              Export PDF
            </button>
            {user.is_admin && (
              <button
                type="button"
                className="button button-text is-danger exam-delete"
                onClick={() => setIsDeleteOpen(true)}
              >
                Delete exam
              </button>
            )}
          </div>

          <ProgressPanel examSlug={examSlug} questionsUrl={questionsUrl} progress={progress} />
          <AttemptHistory examSlug={examSlug} />

          <div className="exam-columns">
            <ExamAbout exam={exam} onSaved={examFetch.reload} />

            <section className="exam-panel">
              <h2 className="panel-title">Questions</h2>
              <dl className="stat-list">
                <div>
                  <dt>Verified</dt>
                  <dd>{exam.status_counts.Verified}</dd>
                </div>
                <div>
                  <dt>Unverified</dt>
                  <dd>{exam.status_counts.Unverified}</dd>
                </div>
                {Object.entries(exam.type_counts).map(([type, count]) => (
                  <div key={type}>
                    <dt>{TYPE_LABELS[type]}</dt>
                    <dd>{count}</dd>
                  </div>
                ))}
                {exam.contexts
                  .filter(context => context.kind !== 'none' && context.count > 0)
                  .map(context => (
                    <div key={context.kind}>
                      <dt>{CONTEXT_LABELS[context.kind]}</dt>
                      <dd>{context.count}</dd>
                    </div>
                  ))}
              </dl>
            </section>
          </div>

          {isDeleteOpen && (
            <ConfirmDeleteDialog
              title={`Delete ${exam.code}?`}
              confirmText={exam.code}
              warning="It is hidden for everyone, with all its questions, case studies, flags and PDFs. Only continue if the exam should be gone."
              onClose={() => setIsDeleteOpen(false)}
              onConfirm={async () => {
                await api.deleteExam(examSlug);
                refreshUser();
                navigate(`/${providerSlug}`, { state: { notice: `${exam.code} deleted.` } });
              }}
            >
              <p>
                This hides <strong>{exam.title}</strong> with all {exam.question_count} questions, its areas, case
                studies and scenarios.
              </p>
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
