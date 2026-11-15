import { FieldError, RemoveButton } from '../../shared/ui/FormBits.jsx';

/**
 * One row of a list in the question form: an input (`id`, `label` as its aria-label, `onChange` gets the
 * text) with a remove button and the row's `error`; `lead` and `middle` are extra controls before and
 * after the input.
 */
export default function EditorRow({
  id,
  value,
  placeholder,
  label,
  isInvalid = false,
  onChange,
  removeLabel,
  onRemove,
  isRemoveDisabled,
  error,
  lead,
  middle,
}) {
  return (
    <div>
      <div className="editor-row">
        {lead}
        <input
          className="editor-input"
          id={id}
          aria-invalid={isInvalid}
          value={value}
          placeholder={placeholder}
          aria-label={label}
          onChange={event => onChange(event.target.value)}
        />
        {middle}
        <RemoveButton label={removeLabel} onClick={onRemove} isDisabled={isRemoveDisabled} />
      </div>
      <FieldError message={error} />
    </div>
  );
}
