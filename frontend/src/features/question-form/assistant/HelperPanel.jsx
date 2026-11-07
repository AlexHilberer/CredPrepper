import { useRef, useState } from 'react';
import { clipboardImage } from './pasteTarget.js';
import Icon from '../../../shared/ui/Icon.jsx';

const MAX_PICTURES = 3;

function Message({ message, canUndo, onUndo }) {
  return (
    <li className={`helper-message is-${message.role}`}>
      {message.images?.length > 0 && (
        <span className="helper-pictures">
          {message.images.map(url => (
            <a key={url} href={url} target="_blank" rel="noreferrer">
              <img src={url} alt="Attached picture" loading="lazy" />
            </a>
          ))}
        </span>
      )}
      {message.content && <p>{message.content}</p>}
      {message.changed && (
        <span className="helper-applied">
          <span className="chip chip-success">Question updated</span>
          {canUndo && (
            <button type="button" className="button button-text" onClick={onUndo}>
              <Icon name="undo" />
              Undo
            </button>
          )}
        </span>
      )}
      {message.undone && <span className="chip">Change undone</span>}
    </li>
  );
}

/** Chat with the question assistant: paste or drop a screenshot, ask for changes; its changes go into the form. */
export default function HelperPanel({ helper }) {
  const [text, setText] = useState('');
  const [files, setFiles] = useState([]);
  const fileInput = useRef(null);
  const log = useRef(null);
  const { messages, isSending, error, send, undo, clear, undoableId } = helper;

  const attach = incoming => setFiles(current => [...current, ...incoming].slice(0, MAX_PICTURES));
  const picturesIn = data => [...(data?.files ?? [])].filter(file => file.type.startsWith('image/'));

  async function submit(event) {
    event?.preventDefault();
    if (isSending || (!text.trim() && files.length === 0)) return;
    const sent = await send({ text, files });
    if (sent) {
      setText('');
      setFiles([]);
    }
    requestAnimationFrame(() => log.current?.scrollTo({ top: log.current.scrollHeight }));
  }

  function handlePaste(event) {
    if (!clipboardImage(event.clipboardData)) return;
    event.preventDefault();
    attach(picturesIn(event.clipboardData));
  }

  function handleDrop(event) {
    const dropped = picturesIn(event.dataTransfer);
    if (dropped.length === 0) return;
    event.preventDefault();
    attach(dropped);
  }

  return (
    <section
      className="helper-panel"
      onDragOver={event => event.preventDefault()}
      onDrop={handleDrop}
      aria-label="Question assistant"
    >
      {messages.length === 0 ? (
        <p className="helper-empty">
          Paste (Ctrl+V) or drop a screenshot of a question and it becomes the question layout. Then ask for changes,
          for example “the correct answer is C” or “make this a dropdown”. I remember this conversation for this
          question.
        </p>
      ) : (
        <ul className="helper-log" ref={log} role="log" aria-live="polite">
          {messages.map(message => (
            <Message key={message.id} message={message} canUndo={message.id === undoableId} onUndo={undo} />
          ))}
        </ul>
      )}
      {isSending && (
        <p className="helper-thinking" role="status">
          <span className="task-spinner" aria-hidden="true" />
          Thinking…
        </p>
      )}
      {error && (
        <p className="message message-error" role="alert">
          {error}
        </p>
      )}
      <div className="helper-composer">
        {files.length > 0 && (
          <ul className="helper-attachments">
            {files.map((file, position) => (
              <li key={`${file.name}-${position}`} className="chip">
                {file.name || 'Pasted picture'}
                <button
                  type="button"
                  aria-label={`Remove ${file.name || 'picture'}`}
                  onClick={() => setFiles(files.filter((_, at) => at !== position))}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
        <textarea
          className="editor-input"
          rows={3}
          value={text}
          onChange={event => setText(event.target.value)}
          onPaste={handlePaste}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey) submit(event);
          }}
          placeholder="Ask for a change, or paste a screenshot…"
          aria-label="Message to the assistant"
        />
        <div className="helper-actions">
          <input
            ref={fileInput}
            type="file"
            accept="image/*"
            multiple
            hidden
            onChange={event => {
              attach([...event.target.files]);
              event.target.value = '';
            }}
          />
          <button
            type="button"
            className="button button-text"
            onClick={() => fileInput.current.click()}
            disabled={isSending}
          >
            <Icon name="upload" />
            Attach picture
          </button>
          {messages.length > 0 && (
            <button type="button" className="button button-text" onClick={clear} disabled={isSending}>
              New conversation
            </button>
          )}
          <button
            type="button"
            onClick={submit}
            className="button button-primary"
            disabled={isSending || (!text.trim() && files.length === 0)}
          >
            <Icon name="arrow-right" />
            Send
          </button>
        </div>
      </div>
    </section>
  );
}
