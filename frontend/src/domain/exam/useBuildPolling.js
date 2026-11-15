import usePollWhile from '../../shared/hooks/usePollWhile.js';
import { QUESTION_POLL_MS } from '../check/checks.js';
import { isBuilding } from './exportOptions.js';

/** Reloads a PDF list every few seconds while any of its variants is building. */
export default function useBuildPolling(variants, reload, intervalMs = QUESTION_POLL_MS) {
  usePollWhile(isBuilding(variants), reload, intervalMs);
}
