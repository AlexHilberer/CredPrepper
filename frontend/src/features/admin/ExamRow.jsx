import { Link } from 'react-router-dom';
import Switch from '../../shared/ui/Switch.jsx';
import { formatNumber } from '../../shared/lib/format.js';

export default function ExamRow({ exam, change, levels, onChange, onRename, onDelete }) {
  const isRetired = change.is_retired ?? exam.is_retired;
  const level = change.level ?? exam.level ?? '';
  const isChanged = Object.keys(change).length > 0;
  return (
    <tr className={isChanged ? 'is-changed' : ''}>
      <td>
        <Link to={`/${exam.provider}/${exam.slug}`} className="exam-code">
          {exam.code}
        </Link>{' '}
        <span className="catalog-title">{exam.title}</span>
      </td>
      <td className="number">{formatNumber(exam.question_count)}</td>
      <td>
        <select
          value={level}
          onChange={event => onChange({ level: event.target.value })}
          aria-label={`${exam.code} level`}
          disabled={levels.length === 0}
        >
          <option value="">{levels.length ? 'Other' : 'No levels yet'}</option>
          {levels.map(name => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
      </td>
      <td>
        <Switch
          checked={!isRetired}
          onChange={isActive => onChange({ is_retired: !isActive })}
          aria-label={`${exam.code} active`}
        >
          {isRetired ? 'Retired' : 'Active'}
          {isChanged && <span className="unsaved-mark"> · unsaved</span>}
        </Switch>
      </td>
      <td className="catalog-actions">
        <button type="button" className="card-action" onClick={onRename} aria-label={`Rename ${exam.code}`}>
          Rename
        </button>
        <button type="button" className="card-action is-danger" onClick={onDelete}>
          Delete
        </button>
      </td>
    </tr>
  );
}
