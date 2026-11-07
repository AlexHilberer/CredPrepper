import { useEffect, useReducer, useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { countStates } from '../../domain/exam/exportOptions.js';
import { examsToQueue, initialRebuild, rebuildProgress, rebuildReducer } from './rebuildProgress.js';
import useFetch from '../../shared/hooks/useFetch.js';

const POLL_MS = 8000;

/** The admin PDF list with queueing (one exam per request) and progress, polling while PDFs are building. */
export default function useRebuildQueue() {
  const exams = useFetch(api.adminExports, []);
  const [state, dispatch] = useReducer(rebuildReducer, initialRebuild);
  const [error, setError] = useState(null);
  const rows = exams.data ?? [];
  const counts = countStates(rows.flatMap(exam => exam.variants));

  useEffect(() => {
    if (exams.data) dispatch({ type: 'refetched', building: counts.building, failed: counts.failed });
    if (!exams.data || !counts.building) return undefined;
    const timer = setTimeout(exams.reload, POLL_MS);
    return () => clearTimeout(timer);
  }, [exams.data, exams.error]);

  async function rebuild(mode, onlySlug = null) {
    const targets = examsToQueue(rows, mode, onlySlug);
    if (targets.length === 0) return;
    setError(null);
    dispatch({ type: 'queue-started', total: targets.length });
    let queued = 0;
    try {
      for (const [index, slug] of targets.entries()) {
        const result = await api.refreshExports({ mode, exam: slug });
        queued += result.queued;
        dispatch({ type: 'queue-step', done: index + 1, queued: result.queued });
      }
    } catch (queueError) {
      setError(`Queuing stopped after ${queued} PDFs: ${queueError.message}`);
    }
    dispatch({ type: 'queue-ended' });
    exams.reload();
  }

  async function buildOne(slug, key) {
    setError(null);
    try {
      await api.buildExport(slug, key);
      dispatch({ type: 'one-queued' });
    } catch (buildError) {
      setError(buildError.message);
    }
    exams.reload();
  }

  return {
    exams,
    rows,
    counts,
    queue: state.queue,
    finished: state.finished,
    progress: rebuildProgress(state.queued, counts.building),
    error,
    rebuild,
    buildOne,
  };
}
