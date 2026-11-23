import { useId, useState } from 'react';
import useAction from '../../shared/hooks/useAction.js';
import { MAX_TEXT } from '../../domain/question/flags.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import { FieldError } from '../../shared/ui/FormBits.jsx';
import { validateMessage } from './flagThread.js';

/** A message box with Send; `send(text)` returns the updated flag, which goes to `onSent`. */
export default function ReplyForm({ label, send, onSent }) {
  const id = useId();
  const [text, setText] = useState('');
  const [problem, setProblem] = useState('');
  const sending = useAction(async () => onSent(await send(text.trim())));

  async function submit(event) {
    event.preventDefault();
    const found = validateMessage(text);
    setProblem(found);
    if (!found && (await sending.run())) setText('');
  }

  return (
    <form className="flag-reply-form" onSubmit={submit}>
      <label className="editor-label" htmlFor={id}>
        {label}
      </label>
      <textarea
        id={id}
        className="editor-textarea"
        rows={3}
        maxLength={MAX_TEXT}
        value={text}
        onChange={event => setText(event.target.value)}
      />
      <FieldError message={problem} />
      <ErrorNote error={sending.error} />
      <div className="flag-reply-actions">
        <span className="hint">
          {text.trim().length} / {MAX_TEXT}
        </span>
        <button type="submit" className="button button-primary" disabled={sending.isBusy}>
          {sending.isBusy ? 'Sending…' : 'Send'}
        </button>
      </div>
    </form>
  );
}
