import Chip from '../../shared/ui/Chip.jsx';
import { STATE_CHIP, STATE_LABELS } from './exportOptions.js';

export default function StateChip({ state, count }) {
  const label = count === undefined ? STATE_LABELS[state] : `${count} ${STATE_LABELS[state].toLowerCase()}`;
  return <Chip tone={STATE_CHIP[state]}>{label}</Chip>;
}
