/** A collapsible provider or exam row: `name`, `meta` beside it, `actions` at the end of the summary, `children` when open. */
export default function CollapsibleRow({ name, meta, actions, isOpen, children }) {
  return (
    <details className="catalog-provider" open={isOpen}>
      <summary>
        <span className="catalog-provider-name">{name}</span>
        {meta}
        <span className="catalog-actions">{actions}</span>
      </summary>
      {children}
    </details>
  );
}
