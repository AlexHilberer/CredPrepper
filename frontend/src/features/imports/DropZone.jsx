import { megabytesText } from './importStatus.js';
import Icon from '../../shared/ui/Icon.jsx';

const ACCEPT = '.json,.zip,.pdf,application/json,application/zip,application/pdf';

/**
 * Where a file is dropped or chosen; while one is being sent it becomes a progress card that says
 * to keep the tab open.
 */
export default function DropZone({ isDragging, onDraggingChange, onFiles, upload, progress, onCancel }) {
  if (upload.isBusy) {
    const percent = progress.total ? Math.min(100, Math.round((progress.sent / progress.total) * 100)) : 0;
    return (
      <section className="upload-card" aria-label="Upload in progress">
        <div className="upload-card-head">
          <Icon name="upload" />
          <strong className="upload-card-name">{progress.name}</strong>
          <span className="upload-card-percent">{percent}%</span>
        </div>
        <div
          className="progress-bar"
          role="progressbar"
          aria-label="Upload progress"
          aria-valuenow={percent}
          aria-valuemin="0"
          aria-valuemax="100"
        >
          <span style={{ width: `${percent}%` }} />
        </div>
        <p className="upload-card-size">{megabytesText(progress.sent, progress.total)} sent</p>
        <p className="upload-card-note">
          <strong>Keep this browser tab open until the upload has finished.</strong>
        </p>
        <div className="form-actions">
          <button type="button" className="button button-text" onClick={onCancel}>
            <Icon name="close" />
            Cancel the upload
          </button>
        </div>
      </section>
    );
  }
  return (
    <label
      className={`dropzone ${isDragging ? 'is-dragging' : ''}`}
      onDragOver={event => {
        event.preventDefault();
        onDraggingChange(true);
      }}
      onDragLeave={() => onDraggingChange(false)}
      onDrop={event => {
        event.preventDefault();
        onDraggingChange(false);
        onFiles(event.dataTransfer.files);
      }}
    >
      <input
        type="file"
        accept={ACCEPT}
        onChange={event => {
          onFiles(event.target.files);
          event.target.value = '';
        }}
      />
      <Icon name="upload" className="dropzone-icon" />
      <strong>Drop a file here or choose one</strong>
      <span className="dropzone-types">
        <span className="chip">PDF</span>
        <span className="chip">JSON</span>
        <span className="chip">ZIP</span>
      </span>
      <span className="hint">Up to 900 MB (a JSON file alone up to 200 MB)</span>
    </label>
  );
}
