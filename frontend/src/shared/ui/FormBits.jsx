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
