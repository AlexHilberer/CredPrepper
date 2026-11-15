import { useRef, useState } from 'react';
import { analytics } from '../../shared/lib/analytics.js';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Status from '../../shared/ui/Status.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import DropZone from './DropZone.jsx';
import useLeaveWarning from '../../shared/hooks/useLeaveWarning.js';
import { isRunning, listedStatus, progressText } from './importStatus.js';
import { uploadPieces } from './uploadPieces.js';
import Icon from '../../shared/ui/Icon.jsx';
import PageTitle from '../../shared/ui/PageTitle.jsx';

export default function Imports() {
  const navigate = useNavigate();
  const jobs = useFetch(api.imports, []);
  const [isDragging, setIsDragging] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const [progress, setProgress] = useState({ sent: 0, total: 0, name: '' });
  const isCancelled = useRef(false);
  const upload = useAction({ label: 'The upload', success: 'Upload finished.', slowAfter: null }, async file => {
    isCancelled.current = false;
    setProgress({ sent: 0, total: file.size, name: file.name });
    const job = await api.createImport(file.name, file.size);
    try {
      const pieces = await uploadPieces(file, {
        pieceSize: job.piece_size,
        send: (index, piece) => api.sendImportPiece(job.id, index, piece),
        onProgress: sent => setProgress(previous => ({ ...previous, ...sent })),
        isCancelled: () => isCancelled.current,
      });
      await api.completeImport(job.id, pieces);
    } catch (error) {
      await api.deleteImport(job.id).catch(() => {});
      throw error;
    }
    analytics.trackEvent('import_uploaded', {
      megabytes: Math.round(file.size / 2 ** 20),
      kind: file.name.split('.').pop().toLowerCase(),
    });
    navigate(`/import/${job.id}`);
  });
  useLeaveWarning(upload.isBusy);
  const take = files => {
    if (files[0] && !upload.isBusy) upload.run(files[0]);
  };

  return (
    <div className="import-column">
      <PageTitle>Import questions</PageTitle>
      <p className="editor-intro">
        Upload a PDF dump, a JSON file, or a ZIP with a JSON file and an images folder. Every question is checked,
        compared with the exam's existing questions and reviewed by you before it is added as unverified.
      </p>
      <DropZone
        isDragging={isDragging}
        onDraggingChange={setIsDragging}
        onFiles={take}
        upload={upload}
        progress={progress}
        onCancel={() => {
          isCancelled.current = true;
        }}
      />
      <ErrorNote error={upload.error} />
      {!upload.isBusy && (
        <p className="hint import-example">
          Writing your own file?{' '}
          <a href="/certprepper-questions-example.zip" download>
            Download an example ZIP
          </a>{' '}
          with questions of every type and their images.
        </p>
      )}
      <h2 className="import-heading">
        My imports{jobs.data?.length > 0 && <span className="import-count">{jobs.data.length}</span>}
      </h2>
      <Status fetch={jobs} />
      {jobs.data?.length === 0 && (
        <div className="import-empty">
          <Icon name="upload" />
          <p>
            <strong>No imports yet</strong>
          </p>
          <p className="hint">Files you upload show up here while they are read and until their questions are added.</p>
        </div>
      )}
      <ul className="import-list">
        {jobs.data?.map(job => {
          const status = listedStatus(job);
          return (
            <li key={job.id} className="import-row">
              <Link to={`/import/${job.id}`} className="import-main">
                <span className="import-kind">{(job.kind || 'file').toUpperCase()}</span>
                <span className="import-text">
                  <span className="import-name">{job.filename || job.id}</span>
                  <span className="hint">
                    {job.exam
                      ? `Exam ${job.exam}`
                      : job.new_exam?.code
                        ? `New exam ${job.new_exam.code}`
                        : 'No exam chosen yet'}
                    {job.counts?.total ? ` · ${job.counts.total} questions` : ''}
                    {job.counts?.pending > 0 && !isRunning(job) ? ` · ${job.counts.pending} to review` : ''} ·{' '}
                    {formatDateTime(job.created_at)}
                    {job.user ? ` · ${job.user}` : ''}
                  </span>
                </span>
              </Link>
              <span className={`chip chip-${status.tone}`}>{status.label}</span>
              <button
                type="button"
                className="card-action is-danger"
                onClick={() => setDeleting(job)}
                aria-label={`Delete ${job.filename || job.id}`}
                title="Delete this import"
              >
                <Icon name="trash" />
              </button>
              {isRunning(job) && (
                <div className="import-row-progress">
                  <span className="hint">
                    {progressText(job)}
                    {job.progress?.total > 0 ? ` · ${job.progress.done} of ${job.progress.total}` : ''}
                  </span>
                  {job.progress?.total > 0 && (
                    <div
                      className="progress-bar"
                      role="progressbar"
                      aria-valuenow={job.progress.done}
                      aria-valuemin="0"
                      aria-valuemax={job.progress.total}
                    >
                      <span style={{ width: `${Math.round((job.progress.done / job.progress.total) * 100)}%` }} />
                    </div>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {deleting && (
        <ConfirmDialog
          title="Delete this import?"
          message="The file and the unreviewed questions are removed. Questions already added to an exam stay."
          actionLabel="Deleting the import"
          successMessage="Import deleted. Its files are removed in the background."
          onConfirm={async () => {
            await api.deleteImport(deleting.id);
            jobs.reload();
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </div>
  );
}
