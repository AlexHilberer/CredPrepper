import { api } from '../../shared/lib/api.js';
import useFetch from '../../shared/hooks/useFetch.js';

/** The person's recorded attempts of one exam, newest first (`data`), with `reload`; shared by the exam tile and the history. */
export default function useAttempts(examSlug) {
  return useFetch(() => api.attempts(examSlug), [examSlug]);
}
