import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api.js';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import ErrorNote from '../components/ErrorNote.jsx';
import Status from '../components/Status.jsx';
import { formatDateTime } from '../format.js';
import useAction from '../hooks/useAction.js';
import useFetch from '../hooks/useFetch.js';
import { STATUS_LABELS, STATUS_TONES } from '../importStatus.js';

const ACCEPT = '.json,.zip,application/json,application/zip';

export default function Imports() {
  const navigate = useNavigate();
  const jobs = useFetch(api.imports, []);
  const [isDragging, setIsDragging] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const upload = useAction(async file => {
    const job = await api.uploadImport(file);
    navigate(`/import/${job.id}`);
  });
  const take = files => files[0] && upload.run(files[0]);

  return (
    <>
      <h1>Import questions</h1>
      <p className="editor-intro">Upload a JSON file, or a ZIP with a JSON file and an images folder. Every question is checked, compared with the exam's existing questions and reviewed by you before it is added as unverified.</p>
      <label
        className={`dropzone ${isDragging ? 'is-dragging' : ''}`}
        onDragOver={event => { event.preventDefault(); setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={event => { event.preventDefault(); setIsDragging(false); take(event.dataTransfer.files); }}
      >
        <input type="file" accept={ACCEPT} disabled={upload.isBusy} onChange={event => { take(event.target.files); event.target.value = ''; }} />
        <strong>{upload.isBusy ? 'Uploading…' : 'Drop a file here or choose one'}</strong>
        <span className="hint">JSON or ZIP, up to 25 MB, at most 2,000 questions</span>
      </label>
      <ErrorNote error={upload.error} />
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
            <button type="button" className="button button-text" onClick={() => setDeleting(job)}>Delete</button>
          </li>
        ))}
      </ul>
      {deleting && (
        <ConfirmDialog
          title="Delete this import?"
          message="The file and the unreviewed questions are removed. Questions already added to an exam stay."
          onConfirm={async () => { await api.deleteImport(deleting.id); jobs.reload(); }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );
}
