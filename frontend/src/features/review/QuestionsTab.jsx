import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { summaryRows, verdictLabel, verdictTone } from '../../domain/check/checks.js';
import ExamPicker from '../../domain/exam/ExamPicker.jsx';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import useMaintainedExams from '../../shared/hooks/useMaintainedExams.js';
import usePagedList from '../../shared/hooks/usePagedList.js';
import { useAuth } from '../../shared/session/auth.jsx';
import { optimistically } from '../../shared/lib/optimistic.js';
import Chip from '../../shared/ui/Chip.jsx';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import ListFooter from '../../shared/ui/ListFooter.jsx';
import Pagination from '../../shared/ui/Pagination.jsx';
import Segmented from '../../shared/ui/Segmented.jsx';
import Status from '../../shared/ui/Status.jsx';
import BrowseFilters from './BrowseFilters.jsx';
import {
  PAGE_SIZE,
  PRESETS,
  PROBLEM_LABELS,
  STATES,
  VERIFIER_STATES,
  browseRequest,
  emptyText,
  presetOf,
  searchHint,
  verifierStateOf,
  visiblePresets,
} from './browse.js';
import HelpTip from '../../shared/ui/HelpTip.jsx';
import { REVIEW_HELP } from './reviewHelp.js';
import { leavesOpenList } from './problemNotices.js';
import ReviewQuestionItem from './ReviewQuestionItem.jsx';
import useCheckRun from './useCheckRun.js';
import useProblemActions from './useProblemActions.js';
import useVerifierCounts from './useVerifierCounts.js';

const STOPPED = {
  done: 'Finished.',
  stalled: 'Nothing changed for a while, so this page stopped waiting. The checks may still be running; reload later.',
};

/**
 * Every question of the exams a person maintains in one list: pick an exam (or all), a preset (what needs
 * review, no area or reveal-only, retired, the verifier's findings, all), narrow it by search, area, type and check
 * result. Admins can also select questions to check; `onChanged(notice)` reports a change to the page.
 */
export default function QuestionsTab({ onChanged }) {
  const { user } = useAuth();
  const scope = useMaintainedExams();
  const list = usePagedList({ load: params => api.browseQuestions(browseRequest(params)), pageSize: PAGE_SIZE });
  const { get, getAll, update, search, data } = list;
  const exam = get('exam');
  const preset = presetOf(get('preset'));
  const verifierState = verifierStateOf(get('preset'), get('check'));
  const problem = get('problem');
  const state = STATES.some(([id]) => id === get('state')) ? get('state') : 'open';
  const selected = { area: getAll('area'), type: getAll('type'), verdict: getAll('verdict') };
  const hint = searchHint(search.text, exam);
  const isNarrowed = Boolean(search.query || problem) || Object.values(selected).some(values => values.length > 0);

  const summary = useFetch(() => (exam ? api.examChecks(exam) : Promise.resolve(null)), [exam]);
  const areas = useFetch(() => (exam ? api.examAreas(exam) : Promise.resolve(null)), [exam]);
  const counts = data?.counts;
  const presets = visiblePresets(counts, summary.data, preset);
  const isCheckable = presets.some(item => item.needsCheck);
  const isVerifier = preset === 'verifier';
  const describe = PRESETS.find(item => item.id === preset).describe;

  const verifierScope = [exam, search.query, ...selected.area, ...selected.type].join('|');
  const stateCounts = useVerifierCounts({
    request: browseRequest({ get, getAll, page: 1 }),
    isActive: isVerifier,
    key: verifierScope,
  });
  const scopeKey = [
    exam,
    preset,
    verifierState,
    search.query,
    problem,
    state,
    ...selected.area,
    ...selected.type,
    ...selected.verdict,
  ].join('|');
  const reloadAll = () => {
    list.reload();
    stateCounts.reload();
  };
  const check = useCheckRun({ scopeKey, onFinished: reloadAll });
  const [isAsking, setIsAsking] = useState(false);
  const allIds = (!list.isSwitching && data?.all_ids) || [];
  const isAllPicked = allIds.length > 0 && allIds.every(id => check.picked.has(id));
  const isCapped = !list.isSwitching && (data?.count ?? 0) > allIds.length;
  const isLoadingList = (list.isLoading && !data) || list.isSwitching;

  const changed = text => {
    onChanged(text);
    reloadAll();
  };
  const afterWrite = (question, text) => {
    onChanged(`Question #${question.number} of ${question.exam_code} ${text}.`);
  };
  const verify = useAction({ label: 'Verifying the question', success: 'Question verified.' }, async question => {
    const leaves = preset === 'unverified';
    await optimistically({
      apply: () => leaves && list.hide(question.id),
      revert: () => leaves && list.restore(question.id),
      save: () => api.verifyQuestion(question.id, question.version),
    });
    afterWrite(question, 'verified');
    if (!leaves) list.reload();
  });
  const unverify = useAction(
    { label: 'Setting the question to unverified', success: 'Question set to unverified.' },
    async question => {
      await api.unverifyQuestion(question.id, question.version);
      afterWrite(question, 'set to unverified');
      list.reload();
    },
  );
  const problemActions = useProblemActions(
    text => onChanged(text),
    (question, problemId) =>
      preset === 'problems' && state === 'open' && leavesOpenList(question, problemId)
        ? { apply: () => list.hide(question.id), revert: () => list.restore(question.id) }
        : null,
  );
  const leavesOnRetire = ['unverified', 'retired'].includes(preset);

  const setExam = next => update({ exam: next, area: [] });
  const submitSearch = event => {
    event.preventDefault();
    if (!hint) search.submit();
  };
  const tabCount = item =>
    counts && !item.needsCheck ? counts[item.id] - (item.id === preset ? list.hiddenCount : 0) : null;
  const stateCount = item => stateCounts.data?.[item.id];

  return (
    <section className="questions-tab">
      <div className="toolbar">
        <ExamPicker
          exams={scope.mine}
          exam={exam}
          onChange={setExam}
          searchLabel="Search exams for questions"
          emptyLabel="All exams"
        />
      </div>
      <form className="toolbar" role="search" onSubmit={submitSearch}>
        <input
          className="search"
          type="search"
          placeholder={exam ? 'Search the question text or number' : 'Search the text of all exams'}
          aria-label="Search the question text"
          value={search.text}
          onChange={event => search.setText(event.target.value)}
        />
        <button type="submit" className="button button-secondary">
          Search
        </button>
        {hint && (
          <span className="hint" role="status">
            {hint}
          </span>
        )}
        {!exam && <HelpTip label="searching all exams">{REVIEW_HELP.search}</HelpTip>}
      </form>
      <Status fetch={scope} />
      {scope.isLoaded && scope.mine.length === 0 && <p className="message">You do not maintain any exam.</p>}
      <div className="browse-presets">
        <Segmented
          label="Show questions"
          value={preset}
          onChange={next =>
            update({ preset: next === 'unverified' ? '' : next, check: '', problem: '', state: '', verdict: [] })
          }
          options={presets.map(item => [
            item.id,
            tabCount(item) === null ? item.label : `${item.label} (${tabCount(item)})`,
          ])}
        />
      </div>
      <p className="hint">
        {describe}
        {preset === 'problems' && (
          <>
            <HelpTip label="No area">{REVIEW_HELP.noArea}</HelpTip>
            <HelpTip label="Reveal only">{REVIEW_HELP.revealOnly}</HelpTip>
          </>
        )}
      </p>
      {isVerifier && (
        <>
          <div className="browse-presets">
            <Segmented
              label="Verifier state"
              value={verifierState}
              onChange={next => update({ preset: 'verifier', check: next === 'findings' ? '' : next, verdict: [] })}
              options={VERIFIER_STATES.map(item => [
                item.id,
                stateCount(item) === undefined ? item.label : `${item.label} (${stateCount(item)})`,
              ])}
            />
          </div>
          <p className="hint">
            {VERIFIER_STATES.find(item => item.id === verifierState).describe}
            <HelpTip label="the verifier">{REVIEW_HELP.verifier}</HelpTip>
          </p>
        </>
      )}
      {preset === 'problems' && (
        <div className="toolbar">
          <label className="field">
            Problem
            <select value={problem} onChange={event => update({ problem: event.target.value })}>
              <option value="">All problems</option>
              {Object.entries(PROBLEM_LABELS).map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Show
            <select
              value={state}
              onChange={event => update({ state: event.target.value === 'open' ? '' : event.target.value })}
            >
              {STATES.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      <BrowseFilters
        areas={areas.data?.areas ?? []}
        selected={selected}
        onChange={(key, values) => update({ [key]: values })}
        showVerdicts={isCheckable && !(isVerifier && verifierState === 'ok')}
        counts={summary.data?.summary}
      />
      {summary.data && (
        <>
          <p className="hint">
            {summary.data.checkable
              ? `Questions are checked against Microsoft Learn. ${summary.data.checked} checked, ${summary.data.pending} not checked yet.`
              : 'This provider has no documentation source yet, so its questions cannot be checked.'}
          </p>
          {summary.data.checkable && summaryRows(summary.data.summary).length > 0 && (
            <ul className="check-summary">
              {summaryRows(summary.data.summary).map(([verdict, count]) => (
                <li key={verdict}>
                  <Chip tone={verdictTone(verdict)}>{verdictLabel(verdict)}</Chip> {count}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      {user.is_admin && (
        <div className="check-actions">
          <label className="check-select-all">
            <input
              type="checkbox"
              checked={isAllPicked}
              disabled={allIds.length === 0}
              onChange={() => check.setPicked(isAllPicked ? new Set() : new Set(allIds))}
            />
            {isCapped ? `Select the first ${allIds.length} of ${data.count}` : `Select all (${allIds.length})`}
          </label>
          {isCapped && <HelpTip label="the selection limit">{REVIEW_HELP.selectCap}</HelpTip>}
          <button
            type="button"
            className="button button-primary"
            onClick={() => setIsAsking(true)}
            disabled={check.picked.size === 0 || check.start.isBusy || check.isRunning}
            title={
              check.isRunning
                ? 'A check is already running.'
                : check.picked.size === 0
                  ? 'Select questions to check first.'
                  : undefined
            }
          >
            <Icon name="verify" />
            Check selected ({check.picked.size})
          </button>
        </div>
      )}
      {check.run?.status === 'running' && (
        <p className="hint" role="status">
          Checking {check.run.queued} questions, {Math.min(check.run.key, check.run.queued)} done…
        </p>
      )}
      {check.run && check.run.status !== 'running' && (
        <p className="hint" role="status">
          {check.run.queued === 0 ? 'Nothing to check.' : STOPPED[check.run.status]}
        </p>
      )}
      <Status isLoading={isLoadingList} error={list.error} />
      {data && !list.isSwitching && (
        <div className="list-summary">
          <span role="status">
            {list.remaining === 0
              ? emptyText(preset, verifierState, isNarrowed)
              : `${list.remaining} ${list.remaining === 1 ? 'question' : 'questions'}`}
          </span>
          {list.remaining > 0 && <HelpTip label="actions on a question">{REVIEW_HELP.actions}</HelpTip>}
          {list.remaining > 0 && (
            <Pagination page={list.page} pageCount={list.pageCount} onChange={next => update({ page: next })} />
          )}
        </div>
      )}
      <ul className={`review-list ${list.isLoading ? 'is-loading' : ''}`}>
        {list.items.map(result => (
          <ReviewQuestionItem
            key={result.id}
            result={result}
            isPicked={user.is_admin ? check.picked.has(result.id) : null}
            onPick={() => check.toggle(result.id)}
            problemActions={problemActions}
            onVerify={verify.run}
            onUnverify={unverify.run}
            onRestored={question => changed(`Question #${question.number} of ${question.exam_code} restored.`)}
            onRetireChange={question => {
              if (leavesOnRetire) list.hide(question.id);
              else list.reload();
              afterWrite(question, question.retired ? 'reactivated' : 'retired');
            }}
            onDeleting={question => list.hide(question.id)}
            onDeleteFailed={question => list.restore(question.id)}
            onDeleted={question => afterWrite(question, 'deleted')}
          />
        ))}
      </ul>
      {!list.isSwitching && list.remaining > 0 && (
        <ListFooter page={list.page} pageCount={list.pageCount} onChange={next => update({ page: next })} />
      )}
      {isAsking && (
        <ConfirmDialog
          title="Check questions?"
          message={`${check.picked.size} selected questions are sent to the model, about 3 at a time. This costs model time.`}
          confirmLabel="Start checking"
          onConfirm={check.start.run}
          onClose={() => setIsAsking(false)}
        />
      )}
    </section>
  );
}
