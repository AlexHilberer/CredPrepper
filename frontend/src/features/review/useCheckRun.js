import { useEffect, useState } from 'react';
import { api } from '../../shared/lib/api.js';
import useAction from '../../shared/hooks/useAction.js';
import { withId, withoutId } from '../../shared/lib/optimistic.js';
import usePollWhile from '../../shared/hooks/usePollWhile.js';
import { EXAM_POLL_MS, nextRun, startRun } from '../../domain/check/checks.js';

/**
 * The admin's selection of questions to check and the run it starts: `picked` ids, `start` queues them and
 * the progress is polled until `onFinished`. The selection and the run are dropped when `scopeKey` changes.
 */
export default function useCheckRun({ scopeKey, onFinished }) {
  const [picked, setPicked] = useState(() => new Set());
  const [run, setRun] = useState(null);
  useEffect(() => {
    setRun(null);
    setPicked(new Set());
  }, [scopeKey]);

  const toggle = id => setPicked(current => (current.has(id) ? withoutId(current, id) : withId(current, id)));
  const start = useAction({ label: 'Queuing the checks' }, async () => {
    const ids = [...picked];
    const { queued, since } = await api.checkSelected(ids);
    setRun(queued > 0 ? { ...startRun(queued, since), ids } : { status: 'done', queued: 0 });
    setPicked(new Set());
  });
  usePollWhile(
    run?.status === 'running',
    async () => {
      const following = nextRun(run, await api.checkProgress(run.ids, run.since));
      setRun(following);
      if (following.status !== 'running') onFinished();
    },
    EXAM_POLL_MS,
  );

  return { picked, toggle, setPicked, run, start, isRunning: run?.status === 'running' };
}
