import { STATE_CHIP, STATE_LABELS } from './exportOptions.js';

export default function StateChip({ state, count }) {
  const label = count === undefined ? STATE_LABELS[state] : `${count} ${STATE_LABELS[state].toLowerCase()}`;
  return <span className={`chip chip-${STATE_CHIP[state] ?? 'muted'}`}>{label}</span>;
}
