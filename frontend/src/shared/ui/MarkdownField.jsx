import { useRef, useState } from 'react';
import { api } from '../lib/api.js';
import { insertAt } from '../lib/listOps.js';
import { listImages, replaceImageUrl } from '../lib/markdownImages.js';
import CropDialog from './CropDialog.jsx';
import RichText from './RichText.jsx';
import { Field } from './FormBits.jsx';

/**
 * A Markdown textarea with image upload; `hasPreview` adds Write/Preview tabs (for places without a
 * live preview next to it).
 */
export default function MarkdownField({
  id,
  label,
  hint,
  value,
  onChange,
  error,
  isRequired = false,
  rows = 5,
  placeholder = '',
  hasPreview = true,
}) {
  const textarea = useRef(null);
  const fileInput = useRef(null);
  const [mode, setMode] = useState('write');
  const [uploadError, setUploadError] = useState(null);
  const [isUploading, setIsUploading] = useState(false);

  const [isDropTarget, setIsDropTarget] = useState(false);
  const [cropping, setCropping] = useState(null);
  const images = listImages(value);
  const latest = useRef({ value, onChange });
  latest.current = { value, onChange };

  async function upload(file) {
    const position = textarea.current?.selectionStart ?? value.length;
    setIsUploading(true);
    setUploadError(null);
    try {
      const { url } = await api.uploadImage(file);
      const current = latest.current.value ?? '';
      latest.current.onChange(insertAt(current, Math.min(position, current.length), `\n![image](${url})\n`));
    } catch (uploadFailure) {
      setUploadError(uploadFailure.message);
    } finally {
      setIsUploading(false);
    }
  }

  function handleFile(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (file) upload(file);
  }

  function imageFrom(dataTransfer) {
    return [...(dataTransfer?.files ?? [])].find(file => file.type.startsWith('image/'));
  }

  function handlePaste(event) {
    const image = imageFrom(event.clipboardData);
    if (!image) return;
    event.preventDefault();
    upload(image);
  }

  function handleDrop(event) {
    setIsDropTarget(false);
    const image = imageFrom(event.dataTransfer);
    if (!image) return;
    event.preventDefault();
    upload(image);
  }

  return (
    <Field id={id} label={label} hint={hint} error={error ?? uploadError} isRequired={isRequired}>
      {control => (
        <div
          className={`markdown-field ${isDropTarget ? 'is-drop-target' : ''}`}
          onDragOver={event => {
            if ([...event.dataTransfer.types].includes('Files')) {
              event.preventDefault();
              setIsDropTarget(true);
            }
          }}
          onDragLeave={() => setIsDropTarget(false)}
          onDrop={handleDrop}
        >
          <div className="markdown-toolbar">
            {hasPreview &&
              ['write', 'preview'].map(tab => (
                <button
                  key={tab}
                  type="button"
                  className={mode === tab ? 'is-active' : ''}
                  onClick={() => setMode(tab)}
                >
                  {tab === 'write' ? 'Write' : 'Preview'}
                </button>
              ))}
            <button
              type="button"
              className="markdown-image"
              onClick={() => fileInput.current.click()}
              disabled={isUploading}
            >
              {isUploading ? 'Uploading…' : '+ Image'}
            </button>
            <input
              ref={fileInput}
              type="file"
              accept="image/png,image/jpeg,image/gif,image/webp"
              hidden
              onChange={handleFile}
            />
          </div>
          {mode === 'write' || !hasPreview ? (
            <textarea
              {...control}
              ref={textarea}
              className="editor-textarea"
              rows={rows}
              value={value}
              placeholder={placeholder}
              onChange={event => onChange(event.target.value)}
              onPaste={handlePaste}
            />
          ) : (
            <div className="markdown-preview">
              {value.trim() ? <RichText markdown={value} /> : <p className="hint">Nothing to preview.</p>}
            </div>
          )}
          {images.length > 0 ? (
            <ul className="markdown-images" aria-label="Pictures in this text">
              {images.map(image => (
                <li key={image.index}>
                  <img src={image.url} alt="" loading="lazy" />
                  <button type="button" className="button button-text" onClick={() => setCropping(image)}>
                    Crop
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          {cropping ? (
            <CropDialog
              url={cropping.url}
              onApply={newUrl =>
                latest.current.onChange(replaceImageUrl(latest.current.value ?? '', cropping.index, newUrl))
              }
              onClose={() => setCropping(null)}
            />
          ) : null}
        </div>
      )}
    </Field>
  );
}
