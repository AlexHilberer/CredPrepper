import { useRef, useState } from 'react';
import { api } from '../../api.js';
import { insertAt } from '../../questionDraft.js';
import RichText from '../RichText.jsx';
import { Field } from './FormBits.jsx';

export default function MarkdownField({ label, hint, value, onChange, error, isRequired = false, rows = 5, placeholder = '' }) {
  const textarea = useRef(null);
  const fileInput = useRef(null);
  const [mode, setMode] = useState('write');
  const [uploadError, setUploadError] = useState(null);
  const [isUploading, setIsUploading] = useState(false);

  async function handleFile(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    setIsUploading(true);
    setUploadError(null);
    try {
      const { url } = await api.uploadImage(file);
      const position = textarea.current?.selectionStart ?? value.length;
      onChange(insertAt(value, position, `\n![image](${url})\n`));
    } catch (uploadFailure) {
      setUploadError(uploadFailure.message);
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <Field label={label} hint={hint} error={error ?? uploadError} isRequired={isRequired}>
      <div className="markdown-field">
        <div className="markdown-toolbar">
          {['write', 'preview'].map(tab => (
            <button key={tab} type="button" className={mode === tab ? 'is-active' : ''} onClick={() => setMode(tab)}>{tab}</button>
          ))}
          <button type="button" className="markdown-image" onClick={() => fileInput.current.click()} disabled={isUploading}>
            {isUploading ? 'uploading…' : '+ image'}
          </button>
          <input ref={fileInput} type="file" accept="image/png,image/jpeg,image/gif,image/webp" hidden onChange={handleFile} />
        </div>
        {mode === 'write'
          ? <textarea ref={textarea} className="editor-textarea" rows={rows} value={value} placeholder={placeholder} aria-label={label} onChange={event => onChange(event.target.value)} />
          : <div className="markdown-preview">{value.trim() ? <RichText markdown={value} /> : <p className="hint">Nothing to preview.</p>}</div>}
      </div>
    </Field>
  );
}
