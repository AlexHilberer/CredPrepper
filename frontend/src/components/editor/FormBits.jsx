export function FieldError({ message }) {
  return message ? <p className="field-error" role="alert">{message}</p> : null;
}

export function Field({ label, hint, error, isRequired = false, children }) {
  return (
    <div className="editor-field">
      <span className="editor-label">{label}{isRequired && <span className="required"> *</span>}</span>
      {hint && <p className="hint">{hint}</p>}
      {children}
      <FieldError message={error} />
    </div>
  );
}

export function AddButton({ onClick, isDisabled = false, children }) {
  return <button type="button" className="add-button" onClick={onClick} disabled={isDisabled}>+ {children}</button>;
}

export function RemoveButton({ onClick, isDisabled = false, label }) {
  return <button type="button" className="row-remove" onClick={onClick} disabled={isDisabled} aria-label={label} title={label}>×</button>;
}
