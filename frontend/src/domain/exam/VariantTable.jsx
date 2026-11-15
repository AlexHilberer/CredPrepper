import Icon from '../../shared/ui/Icon.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import { CONTENT_LABELS, placementNotes } from './exportOptions.js';
import StateChip from './StateChip.jsx';

/** The PDF variants of one exam with their state; `onBuild` (admins) adds a build button per row. */
export default function VariantTable({ variants, onBuild }) {
  return (
    <table className="data-table">
      <thead>
        <tr>
          <th>PDF</th>
          <th>Status</th>
          <th>Built</th>
          <th />
        </tr>
      </thead>
      <tbody>
        {variants.map(variant => (
          <tr key={variant.key}>
            <td>
              {CONTENT_LABELS[variant.content]} <span className="hint">{placementNotes(variant).join(' · ')}</span>
            </td>
            <td>
              <StateChip state={variant.state} />
              {variant.state === 'failed' && variant.error && (
                <details className="export-error">
                  <summary>Why it failed</summary>
                  <pre>{variant.error}</pre>
                </details>
              )}
            </td>
            <td>{formatDateTime(variant.generated_at)}</td>
            <td className="catalog-actions">
              {onBuild && variant.state !== 'building' && (
                <button type="button" className="card-action" onClick={() => onBuild(variant.key)}>
                  <Icon name="refresh" />
                  {variant.url ? 'Rebuild' : 'Build'}
                </button>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
