import Chip from '../../shared/ui/Chip.jsx';

/** The verification status of a question: green when Verified, red otherwise. */
export function StatusChip({ status }) {
  return <Chip tone={status === 'Verified' ? 'success' : 'danger'}>{status}</Chip>;
}
