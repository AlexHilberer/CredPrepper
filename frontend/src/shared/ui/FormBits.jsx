import { useId } from 'react';

export function FieldError({ message, id }) {
  return message ? (
    <p className="field-error" id={id} role="alert">
      {message}
    </p>
  ) : null;
}

/**
 * A labelled form row. Children as a function `(controlProps) => control` (spread `controlProps`
 * onto it) tie the label to the control, and `id` fixes its DOM id so a problem list can focus it;
 * plain children are a group that labels itself.
 */
export function Field({ label, hint, error, isRequired = false, id: fixedId, children }) {
  const generatedId = useId();
  const id = fixedId ?? generatedId;
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined;
  const labelContent = (
    <>
      {label}
      {isRequired && <span className="required"> *</span>}
    </>
  );
  const isControl = typeof children === 'function';
  return (
    <div className="editor-field">
      {isControl ? (
        <label className="editor-label" htmlFor={id}>
          {labelContent}
        </label>
      ) : (
        <span className="editor-label">{labelContent}</span>
      )}
      {hint && (
        <p className="hint" id={`${id}-hint`}>
          {hint}
        </p>
      )}
      {isControl
        ? children({ id, 'aria-describedby': describedBy, 'aria-invalid': error ? true : undefined })
        : children}
      <FieldError message={error} id={`${id}-error`} />
    </div>
  );
}

export function AddButton({ onClick, isDisabled = false, children }) {
  return (
    <button type="button" className="add-button" onClick={onClick} disabled={isDisabled}>
      + {children}
    </button>
  );
}

export function RemoveButton({ onClick, isDisabled = false, label }) {
  return (
    <button
      type="button"
      className="row-remove"
      onClick={onClick}
      disabled={isDisabled}
      aria-label={label}
      title={label}
    >
      ×
    </button>
  );
}

/**
 * Up and down buttons for a row of a list; `className` picks the look and `name` makes the labels
 * specific ("Move <name> up").
 */
export function MoveButtons({ index, count, onMove, name = '', className = 'icon-button' }) {
  const subject = name ? `${name} ` : '';
  return (
    <>
      <button
        type="button"
        className={className}
        onClick={() => onMove(-1)}
        disabled={index === 0}
        aria-label={`Move ${subject}up`}
      >
        ↑
      </button>
      <button
        type="button"
        className={className}
        onClick={() => onMove(1)}
        disabled={index === count - 1}
        aria-label={`Move ${subject}down`}
      >
        ↓
      </button>
    </>
  );
}

/**
 * The footer of a dialog. With `submitLabel` it is Cancel plus a submit button (`tone` is the
 * button look; `onSubmit` makes it a plain button for dialogs without a form), without it a
 * single Close button; `children` come first as extra buttons.
 */
export function DialogFooter({
  onClose,
  isBusy = false,
  submitLabel,
  busyLabel = 'Working…',
  tone = 'primary',
  onSubmit,
  isDisabled = false,
  children,
}) {
  return (
    <footer className="dialog-footer dialog-footer-end">
      {children}
      <button type="button" className="button button-text" onClick={onClose} disabled={isBusy}>
        {submitLabel ? 'Cancel' : 'Close'}
      </button>
      {submitLabel && (
        <button
          type={onSubmit ? 'button' : 'submit'}
          className={`button button-${tone}`}
          onClick={onSubmit}
          disabled={isBusy || isDisabled}
        >
          {isBusy ? busyLabel : submitLabel}
        </button>
      )}
    </footer>
  );
}
