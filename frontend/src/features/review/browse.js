import { TYPE_LABELS } from '../../domain/question/questionTypes.js';

export const PAGE_SIZE = 10;
export const MIN_SEARCH = 3;
export const DEFAULT_PRESET = 'unverified';

/** `needsCheck` marks the presets that only make sense for exams whose provider can be checked. */
export const PRESETS = [
  { id: 'unverified', label: 'Needs review', empty: 'Nothing left to verify.' },
  { id: 'problems', label: 'Problems', empty: 'No open problems.' },
  { id: 'retired', label: 'Retired', empty: 'No retired questions.' },
  { id: 'unchecked', label: 'Not checked', empty: 'Every question is checked.', needsCheck: true },
  { id: 'findings', label: 'Needs a look', empty: 'The checks found nothing to look at.', needsCheck: true },
  { id: 'all', label: 'All', empty: 'No question matches.' },
];

export const PROBLEM_LABELS = { no_area: 'No area', reveal_only: 'Reveal only' };
export const STATES = [
  ['open', 'Open'],
  ['accepted', 'Accepted'],
  ['all', 'Open and accepted'],
];
export const TYPES = Object.entries(TYPE_LABELS);

export const presetOf = text => PRESETS.find(item => item.id === text)?.id ?? DEFAULT_PRESET;

/** The presets to offer: the check ones only when something is (or can be) checked in the scope, or one is open. */
export function visiblePresets(counts, summary, active) {
  const isCheckable = Boolean(summary?.checkable) || (counts?.unchecked ?? 0) > 0 || (counts?.findings ?? 0) > 0;
  return PRESETS.filter(item => !item.needsCheck || isCheckable || item.id === active);
}

/** Why a search cannot run yet, or an empty string. */
export const searchHint = (text, exam) =>
  !exam && text.trim() && text.trim().length < MIN_SEARCH
    ? `Type at least ${MIN_SEARCH} characters to search all exams.`
    : '';

/** The URL params of the tab as the browse request wants them; a too short cross-exam search is left out. */
export function browseRequest({ get, getAll, page }) {
  const exam = get('exam');
  const preset = presetOf(get('preset'));
  const q = searchHint(get('q'), exam) ? '' : get('q');
  return {
    exam,
    q,
    preset,
    area: exam ? getAll('area') : [],
    type: getAll('type'),
    verdict: getAll('verdict'),
    ...(preset === 'problems'
      ? { problem: get('problem'), state: STATES.some(([id]) => id === get('state')) ? get('state') : 'open' }
      : {}),
    page,
    pageSize: PAGE_SIZE,
  };
}

/** One browse result as the question components expect it: exam and problems sit on the question. */
export const rowQuestion = result => ({
  ...result.question,
  exam_slug: result.exam_slug,
  exam_code: result.exam_code,
  provider_slug: result.provider_slug,
  problems: result.problems ?? result.question.problems ?? [],
});

export const editUrl = result =>
  `/${result.provider_slug}/${result.exam_slug}/questions/${result.question.id}/edit?review=1`;

const PRESET_OF_KIND = { unverified: DEFAULT_PRESET, problems: 'problems', retired: 'retired', checks: 'unchecked' };

/** The params for the Questions tab from an old `kind=` list link (unverified, problems, retired, checks), else null. */
export function migrateKind(params) {
  const preset = PRESET_OF_KIND[params.get('kind')];
  if (!preset) return null;
  const next = new URLSearchParams(params);
  next.set('kind', 'questions');
  if (preset === DEFAULT_PRESET) next.delete('preset');
  else next.set('preset', preset);
  return next;
}
