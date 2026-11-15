import { RemoveButton } from '../../shared/ui/FormBits.jsx';

/**
 * The header of a dropdown or target card: its label input when the layout is rows, else its `{{id}}`
 * code, and a button that removes it with its placeholder. `noun` is "Dropdown" or "Target" and
 * `idPrefix` the DOM id stem ("blank" or "slot").
 */
export default function PlaceholderCardHeader({
  layout,
  item,
  index,
  noun,
  idPrefix,
  labelPlaceholder,
  isInvalid,
  onLabel,
  onRemove,
  isRemoveDisabled,
}) {
  return (
    <div className="editor-card-header">
      {layout === 'rows' ? (
        <input
          className="editor-input"
          id={`editor-${idPrefix}-${index}-label`}
          aria-invalid={isInvalid}
          value={item.label}
          placeholder={labelPlaceholder}
          aria-label={`${noun} ${index + 1} label`}
          onChange={event => onLabel(event.target.value)}
        />
      ) : (
        <code className="placeholder-id">{`{{${item.id}}}`}</code>
      )}
      <RemoveButton label={`Remove ${noun.toLowerCase()}`} onClick={onRemove} isDisabled={isRemoveDisabled} />
    </div>
  );
}
