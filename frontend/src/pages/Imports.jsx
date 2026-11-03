import { useState } from 'react';
import { analytics } from '../analytics.js';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api.js';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import ErrorNote from '../components/ErrorNote.jsx';
import Status from '../components/Status.jsx';
import { formatDateTime } from '../format.js';
import useAction from '../hooks/useAction.js';
import useFetch from '../hooks/useFetch.js';
import { STATUS_LABELS, STATUS_TONES } from '../importStatus.js';
import { uploadPieces } from '../uploadPieces.js';
import Icon from '../components/Icon.jsx';
import PageTitle from '../components/PageTitle.jsx';

const ACCEPT = '.json,.zip,.pdf,application/json,application/zip,application/pdf';

export default function Imports() {
  const navigate = useNavigate();
  const jobs = useFetch(api.imports, []);
  const [isDragging, setIsDragging] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const [progress, setProgress] = useState(0);
  const upload = useAction({ label: 'The upload', success: 'Upload finished.', slowAfter: 120000 }, async file => {
    setProgress(0);
    const job = await api.createImport(file.name, file.size);
    try {
      const pieces = await uploadPieces(file, { pieceSize: job.piece_size, send: (index, piece) => api.sendImportPiece(job.id, index, piece), onProgress: setProgress });
      await api.completeImport(job.id, pieces);
    } catch (error) {
      await api.deleteImport(job.id).catch(() => {});
      throw error;
    }
    analytics.trackEvent('import_uploaded', { megabytes: Math.round(file.size / 2 ** 20), kind: file.name.split('.').pop().toLowerCase() });
    navigate(`/import/${job.id}`);
  });
  const take = files => files[0] && upload.run(files[0]);

  return (
    <>
      <PageTitle>Import questions</PageTitle>
      <p className="editor-intro">Upload a PDF dump, a JSON file, or a ZIP with a JSON file and an images folder. Every question is checked, compared with the exam's existing questions and reviewed by you before it is added as unverified.</p>
      <label
        className={`dropzone ${isDragging ? 'is-dragging' : ''}`}
        onDragOver={event => { event.preventDefault(); setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={event => { event.preventDefault(); setIsDragging(false); take(event.dataTransfer.files); }}
      >
        <input type="file" accept={ACCEPT} disabled={upload.isBusy} onChange={event => { take(event.target.files); event.target.value = ''; }} />
        <strong>{upload.isBusy ? `Uploading… ${Math.round(progress * 100)}%` : 'Drop a file here or choose one'}</strong>
        <span className="hint">Up to 900 MB (a JSON file alone up to 200 MB), any number of questions</span>
      </label>
      {upload.isBusy && <progress className="upload-progress" max="1" value={progress} aria-label="Upload progress" />}
      <ErrorNote error={upload.error} />
      <p className="hint">Writing your own file? <a href="/certprepper-questions-example.zip" download>Download an example ZIP</a> with questions of every type and their images.</p>
      <h2>My imports</h2>
      <Status fetch={jobs} />
      {jobs.data?.length === 0 && <p className="message">No imports yet.</p>}
      <ul className="import-list">
        {jobs.data?.map(job => (
          <li key={job.id} className="card import-row">
            <div>
              <Link to={`/import/${job.id}`} className="import-name">{job.filename || job.id}</Link>
              <p className="hint">
                {job.exam ? `Exam ${job.exam}` : (job.new_exam?.code ? `New exam ${job.new_exam.code}` : 'No exam chosen yet')}
                {job.counts?.total ? ` · ${job.counts.total} questions` : ''} · {formatDateTime(job.created_at)}{job.user ? ` · ${job.user}` : ''}
              </p>
            </div>
            <span className={`chip chip-${STATUS_TONES[job.status] ?? 'neutral'}`}>{STATUS_LABELS[job.status] ?? job.status}</span>
            <button type="button" className="button button-text" onClick={() => setDeleting(job)}><Icon name="trash" />Delete</button>
          </li>
        ))}
      </ul>
      {deleting && (
        <ConfirmDialog
          title="Delete this import?"
          message="The file and the unreviewed questions are removed. Questions already added to an exam stay."
          actionLabel="Deleting the import"
          successMessage="Import deleted. Its files are removed in the background."
          onConfirm={async () => { await api.deleteImport(deleting.id); jobs.reload(); }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );
}
