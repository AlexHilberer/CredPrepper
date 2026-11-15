import { api } from '../../shared/lib/api.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { verifierCounts } from './browse.js';

/**
 * The sizes behind the verifier switch for the current exam, search, area and type filters (not the check
 * result filter or the chosen state), read only while the Verifier preset is open. `key` names that scope.
 */
export default function useVerifierCounts({ request, isActive, key }) {
  const scope = { ...request, page: 1, pageSize: 1 };
  return useFetch(
    () =>
      isActive
        ? Promise.all([
            api.browseQuestions({ ...scope, preset: 'all', verdict: [] }),
            api.browseQuestions({ ...scope, preset: 'all', verdict: ['ok'] }),
          ]).then(([all, ok]) => verifierCounts(all, ok))
        : Promise.resolve(null),
    [key, isActive],
  );
}
