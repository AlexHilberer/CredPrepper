import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api.js';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import ImportDetails from '../components/import/ImportDetails.jsx';
import ImportReview from '../components/import/ImportReview.jsx';
import TaskProgress from '../components/import/TaskProgress.jsx';
import ImportSteps from '../components/import/ImportSteps.jsx';
import Status from '../components/Status.jsx';
import useAction from '../hooks/useAction.js';
import useFetch from '../hooks/useFetch.js';
import ErrorNote from '../components/ErrorNote.jsx';
import { isRunning, progressText, STATUS_LABELS, STATUS_TONES } from '../importStatus.js';
import Icon from '../components/Icon.jsx';
import PageTitle from '../components/PageTitle.jsx';

const POLL_MS = 3000;

export default function ImportJob() {
  const { jobId } = useParams();
  const navigate = useNavigate();
  const job = useFetch(() => api.importJob(jobId), [jobId]);
  const [isDeleting, setIsDeleting] = useState(false);
  const data = job.data;
  const retry = useAction(
    { label: 'Trying again', success: 'Trying again. It carries on in the background.' },
    async () => {
      await api.retryImport(jobId);
      job.reload();
    },
  );

  useEffect(() => {
    if (!data || !isRunning(data)) return undefined;
    const timer = setTimeout(job.reload, POLL_MS);
    return () => clearTimeout(timer);
  }, [data, job.reload]);

  const isReviewing = data?.status === 'review' || data?.status === 'done';

  return (
    <div className={`import-column ${isReviewing ? 'is-wide' : ''}`}>
      <p className="breadcrumbs">
        <Link to="/import">Imports</Link>
      </p>
      <PageTitle>{data?.filename || 'Import'}</PageTitle>
      <Status fetch={job} />
      {data && (
        <>
          <div className="import-meta">
            <span className={`chip chip-${STATUS_TONES[data.status] ?? 'neutral'}`}>
              {STATUS_LABELS[data.status] ?? data.status}
            </span>
            <span className="hint">
              {data.exam
                ? `Exam ${data.exam}`
                : data.new_exam?.code
                  ? `New exam ${data.new_exam.code}${data.new_exam.provider_name ? ` (new provider ${data.new_exam.provider_name})` : ''}`
                  : 'No exam chosen yet'}
              {data.user ? ` · ${data.user}` : ''}
            </span>
          </div>
          <ImportSteps job={data} />
          {data.warnings?.length > 0 && (
            <ul className="notice import-warnings" role="status">
              {data.warnings.map(warning => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          )}
          {data.status === 'uploaded' && <ImportDetails job={data} onStarted={job.reload} />}
          {isRunning(data) && data.status !== 'review' && (
            <div className="card import-progress">
              <TaskProgress
                title={progressText(data)}
                done={data.progress?.done ?? 0}
                total={data.progress?.total ?? 0}
                note="You can leave this page. This carries on in the background and stays in your list of imports."
              />
            </div>
          )}
          {data.status === 'uploading' && (
            <p className="message" role="status">
              The upload was interrupted. Delete this import and upload the file again.
            </p>
          )}
          {data.status === 'failed' && (
            <>
              <p className="message message-error" role="alert">
                {data.error || 'The import failed.'}
              </p>
              <div className="form-actions">
                <button type="button" className="button" disabled={retry.isBusy} onClick={retry.run}>
                  <Icon name="refresh" />
                  Try again
                </button>
              </div>
              <ErrorNote error={retry.error} />
            </>
          )}
          {(data.status === 'review' || data.status === 'done') && (
            <ImportReview job={data} reloadJob={job.reload} onDelete={() => setIsDeleting(true)} />
          )}
          {data.status !== 'review' && data.status !== 'done' && (
            <div className="form-actions is-start">
              <button type="button" className="button button-text" onClick={() => setIsDeleting(true)}>
                <Icon name="trash" />
                Delete this import
              </button>
            </div>
          )}
        </>
      )}
      {isDeleting && (
        <ConfirmDialog
          title="Delete this import?"
          message="The file and the unreviewed questions are removed. Questions already added to an exam stay."
          actionLabel="Deleting the import"
          successMessage="Import deleted. Its files are removed in the background."
          onConfirm={async () => {
            await api.deleteImport(jobId);
            navigate('/import');
          }}
          onClose={() => setIsDeleting(false)}
        />
      )}
    </div>
  );
}
