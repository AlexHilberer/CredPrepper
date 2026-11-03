import { api } from '../api.js';
import { acceptNotice, areaNotice } from '../problemNotices.js';
import useAction from './useAction.js';

/** Set-area and accept/reopen actions of a problem list; `onChanged(notice)` runs after each success. */
export default function useProblemActions(onChanged) {
  const { run, error, isBusy } = useAction();
  const setArea = (question, areaId) => run(async () => {
    await api.setQuestionArea(question.exam_slug, question.number, areaId);
    onChanged(areaNotice(question));
  });
  const accept = (question, problemId, isAccepted) => run(async () => {
    await api.acceptProblem(question.id, problemId, isAccepted, question.version);
    onChanged(acceptNotice(question, problemId, isAccepted));
  });
  return { setArea, accept, error, isBusy };
}
