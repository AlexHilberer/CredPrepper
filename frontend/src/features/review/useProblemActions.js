import { api } from '../../shared/lib/api.js';
import { optimistically } from '../../shared/lib/optimistic.js';
import { acceptNotice, areaNotice } from './problemNotices.js';
import useAction from '../../shared/hooks/useAction.js';

/**
 * Set-area and accept/reopen actions of a problem list; `onChanged(notice)` runs after each success.
 * `removal(question, problemId)` may return `{ apply, revert }` when the action takes the question
 * off the list: it is then shown at once and brought back if saving fails.
 */
export default function useProblemActions(onChanged, removal = () => null) {
  const { run, error, isBusy } = useAction();
  const save = (question, problemId, request) => {
    const shown = removal(question, problemId);
    return shown ? optimistically({ ...shown, save: request }) : request();
  };
  const setArea = (question, areaId) =>
    run(async () => {
      await save(question, 'no_area', () => api.setQuestionArea(question.exam_slug, question.number, areaId));
      onChanged(areaNotice(question));
    });
  const accept = (question, problemId, isAccepted) =>
    run(async () => {
      await save(question, isAccepted ? problemId : null, () =>
        api.acceptProblem(question.id, problemId, isAccepted, question.version),
      );
      onChanged(acceptNotice(question, problemId, isAccepted));
    });
  return { setArea, accept, error, isBusy };
}
