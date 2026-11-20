import { useEffect, useReducer, useRef } from 'react';
import { api } from '../../shared/lib/api.js';
import {
  INITIAL_SIMILAR_STATE,
  isSearchable,
  similarReducer,
  similarityBody,
  similarityKey,
} from '../../domain/question/similarity.js';
import { createLatest } from '../../shared/hooks/latest.js';
import useDebouncedValue from '../../shared/hooks/useDebouncedValue.js';

const SEARCH_DELAY_MS = 700;

/**
 * Searches for questions like the draft once typing pauses; `status` is idle, checking, ready,
 * unavailable or disabled.
 */
export default function useSimilarQuestions(examSlug, draft, excludeNumber) {
  const [state, dispatch] = useReducer(similarReducer, INITIAL_SIMILAR_STATE);
  const latest = useRef(createLatest());
  const body = similarityBody(draft, excludeNumber);
  const canSearch = isSearchable(body, draft);
  const debouncedKey = useDebouncedValue(similarityKey(body), SEARCH_DELAY_MS);

  useEffect(() => {
    if (state.status === 'disabled') return undefined;
    if (!canSearch) {
      dispatch({ type: 'idle' });
      return undefined;
    }
    const isCurrent = latest.current.begin();
    dispatch({ type: 'checking' });
    api
      .similarQuestions(examSlug, body)
      .then(response => isCurrent() && dispatch({ type: 'answer', response }))
      .catch(
        failure =>
          isCurrent() && dispatch({ type: 'unavailable', reason: failure.status === 503 ? failure.message : '' }),
      );
    return () => latest.current.cancel();
  }, [debouncedKey, examSlug]);

  const status = !canSearch ? 'idle' : state.status === 'idle' ? 'checking' : state.status;
  return { ...state, status, results: canSearch ? state.results : [] };
}
