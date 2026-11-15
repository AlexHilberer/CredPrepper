import usePollWhile from '../../shared/hooks/usePollWhile.js';
import { isBuilding } from './exportOptions.js';

/** Reloads a PDF list every few seconds while any of its variants is building. */
export default function useBuildPolling(variants, reload, intervalMs = 5000) {
  usePollWhile(isBuilding(variants), reload, intervalMs);
}
