import { describe, expect, it } from 'vitest';
import {
  belongsToFilter,
  applyBulk,
  applyCategory,
  applyDecision,
  bulkDecision,
  canCommit,
  importStep,
  isInterrupted,
  isBudgetPause,
  listedStatus,
  megabytesText,
  STEPS,
  candidateDraft,
  candidateQuestion,
  candidateSubmission,
  commitLabel,
  examLabel,
  filterCounts,
  firstFilterWithItems,
  issueChips,
  isRunning,
  needsApproval,
  progressText,
  shownItem,
} from './importStatus.js';

const THRESHOLDS = { threshold: 0.85, strong_threshold: 0.93 };
const item = (changes = {}) => ({
  index: 4,
  errors: {},
  issues: [],
  matches: [],
  retired: false,
  edited: false,
  preview: {
    type: 'multiple_choice',
    stem: 'Which?',
    explanation: '',
    answer_text: '',
    area: 'Compute',
    panel: null,
    payload: { choices: [], answers: [] },
  },
  ...changes,
});

describe('filterCounts', () => {
  it('reads the summary for every tab and has no all tab', () => {
    expect(
      filterCounts({
        total: 15,
        clean: 10,
        attention: 3,
        duplicate: 2,
        accepted: 4,
        discarded: 1,
        added: 0,
        incomplete: 2,
      }),
    ).toEqual({ attention: 3, duplicate: 2, clean: 10, reveal: 0, incomplete: 2, accepted: 4, discarded: 1, added: 0 });
  });
  it('is all zeros before the job has a summary', () => {
    expect(Object.values(filterCounts(undefined)).every(count => count === 0)).toBe(true);
  });
});

describe('issueChips', () => {
  it('shows every problem with a readable field name', () => {
    const chips = issueChips(
      item({
        errors: {
          stem: 'This field is required.',
          'payload.answers': 'Answers must be distinct choice labels.',
          area_id: 'Unknown area',
        },
      }),
      THRESHOLDS,
    );
    expect(chips.map(chip => chip.text)).toEqual([
      'Question text: This field is required.',
      'Correct answers: Answers must be distinct choice labels.',
      'Area: Unknown area',
    ]);
    expect(chips.every(chip => chip.tone === 'danger')).toBe(true);
  });
  it('names the part of a dropdown, drop target or choice that is wrong', () => {
    const chips = issueChips(
      item({
        errors: {
          'payload.blanks.2.options': 'Add at least 2.',
          'payload.choices.0.text': 'This field is required.',
          'payload.slots.1.answer': 'Pick one of the items.',
        },
      }),
      THRESHOLDS,
    );
    expect(chips.map(chip => chip.text)).toEqual([
      'Dropdown 3 options: Add at least 2.',
      'Choice 1 text: This field is required.',
      'Drop target 2 answer: Pick one of the items.',
    ]);
  });
  it('flags only matches at or above the threshold, strongly when very likely a duplicate', () => {
    expect(issueChips(item({ matches: [{ score: 0.8 }] }), THRESHOLDS)).toEqual([]);
    expect(issueChips(item({ matches: [{ score: 0.9 }] }), THRESHOLDS)[0]).toEqual({
      text: '90% match',
      tone: 'warning',
    });
    expect(issueChips(item({ matches: [{ score: 0.95 }] }), THRESHOLDS)[0].tone).toBe('danger');
  });
  it('mentions retired, edited and the notes', () => {
    expect(
      issueChips(item({ retired: true, edited: true, issues: ['Check the answer'] }), THRESHOLDS).map(
        chip => chip.text,
      ),
    ).toEqual(['Marked retired in the file', 'Edited', 'Check the answer']);
  });
});

describe('candidateQuestion', () => {
  it('looks like a served question that nobody can change', () => {
    const question = candidateQuestion(item());
    expect(question).toMatchObject({
      id: 'import-4',
      number: 5,
      type: 'multiple_choice',
      status: 'Unverified',
      area: 'Compute',
      can_edit: false,
      can_delete: false,
      can_verify: false,
      panel: null,
    });
  });
  it('carries a new case study or scenario', () => {
    const panel = { kind: 'case_study', title: 'Contoso', markdown: 'Text' };
    expect(candidateQuestion(item({ preview: { ...item().preview, panel } })).panel).toMatchObject({
      kind: 'case_study',
      title: 'Contoso',
      markdown: 'Text',
    });
  });
});

describe('the edit dialog form', () => {
  const candidate = item({ draft: { area_id: 7, new_panel: { kind: 'scenario', title: 'T', markdown: 'M' } } });
  it('starts from the candidate with its area and without a case study', () => {
    const draft = candidateDraft(candidate);
    expect(draft).toMatchObject({ type: 'multiple_choice', stem: 'Which?', areaId: '7' });
    expect(draft.panelMode).toBe('none');
  });
  it('submits the edited fields and keeps the new case study or scenario', () => {
    const draft = { ...candidateDraft(candidate), stem: 'Changed?' };
    expect(candidateSubmission(candidate, draft)).toMatchObject({
      stem: 'Changed?',
      area_id: 7,
      panel_id: null,
      new_panel: { kind: 'scenario', title: 'T', markdown: 'M' },
    });
  });
  it('sends no new panel when the candidate has none', () => {
    const plain = item({ draft: { area_id: null } });
    expect(candidateSubmission(plain, candidateDraft(plain)).new_panel).toBeNull();
  });
});

describe('commit and progress', () => {
  it('adds only when something is accepted and counts correctly', () => {
    expect(canCommit({ accepted: 0 })).toBe(false);
    expect(canCommit({ accepted: 2 })).toBe(true);
    expect(commitLabel({ accepted: 1 }, 'DP-700')).toBe('Add 1 question to DP-700');
    expect(commitLabel({ accepted: 87 })).toBe('Add 87 questions');
  });
  it('describes running jobs and approval', () => {
    expect(isRunning({ status: 'processing' })).toBe(true);
    expect(isRunning({ status: 'review' })).toBe(false);
    expect(progressText({ status: 'processing', stage: 'Finding duplicates' })).toBe('Finding duplicates');
    expect(progressText({ status: 'processing', stage: '' })).toBe('Reading the file');
    expect(needsApproval({ exam: null })).toBe(true);
    expect(needsApproval({ exam: 'dp-700' })).toBe(false);
  });
});

describe('firstFilterWithItems', () => {
  it('opens the first tab that has questions: attention, then duplicates, then clean', () => {
    expect(firstFilterWithItems({ attention: 2, duplicate: 5, clean: 9 })).toBe('attention');
    expect(firstFilterWithItems({ attention: 0, duplicate: 5, clean: 9 })).toBe('duplicate');
    expect(firstFilterWithItems({ attention: 0, duplicate: 0, clean: 9, accepted: 1 })).toBe('clean');
    expect(firstFilterWithItems({ accepted: 0, discarded: 0, added: 4 })).toBe('added');
  });
  it('never opens on the reveal-only tab', () => {
    expect(firstFilterWithItems({ reveal: 7, clean: 2 })).toBe('clean');
    expect(firstFilterWithItems({ reveal: 7 })).toBe('attention');
  });
  it('never opens on the incomplete tab', () => {
    expect(firstFilterWithItems({ incomplete: 3, clean: 2 })).toBe('clean');
  });
  it('falls back to needs attention when everything is empty', () => {
    expect(firstFilterWithItems({})).toBe('attention');
    expect(firstFilterWithItems(undefined)).toBe('attention');
  });
});

describe('applyDecision', () => {
  const counts = {
    total: 5,
    clean: 3,
    attention: 1,
    duplicate: 1,
    pending: 5,
    accepted: 0,
    discarded: 0,
    added: 0,
    reveal: 1,
  };
  const candidate = (changes = {}) => ({
    decision: 'pending',
    category: 'clean',
    draft: { type: 'multiple_choice' },
    ...changes,
  });

  it('moves a candidate from undecided to accepted like the server counts it', () => {
    expect(applyDecision(counts, candidate(), 'accepted')).toEqual({ ...counts, clean: 2, pending: 4, accepted: 1 });
  });

  it('puts the candidate back in its category when it becomes undecided again', () => {
    const accepted = applyDecision(counts, candidate(), 'accepted');
    expect(applyDecision(accepted, candidate({ decision: 'accepted' }), 'pending')).toEqual(counts);
  });

  it('keeps the reveal-only tab for undecided and accepted candidates only', () => {
    const reveal = candidate({ category: 'attention', draft: { type: 'answer_reveal' } });
    expect(applyDecision(counts, reveal, 'accepted').reveal).toBe(1);
    expect(applyDecision(counts, reveal, 'discarded').reveal).toBe(0);
    expect(
      applyDecision(counts, candidate({ decision: 'discarded', draft: { type: 'answer_reveal' } }), 'pending').reveal,
    ).toBe(2);
  });

  it('changes nothing for the same decision and never goes below zero', () => {
    expect(applyDecision(counts, candidate(), 'pending')).toBe(counts);
    expect(applyDecision({}, candidate(), 'accepted').pending).toBe(0);
  });

  it('is undone by applying the way back, so a failed save can be rolled back', () => {
    const there = applyDecision(counts, candidate({ category: 'duplicate' }), 'discarded');
    expect(applyDecision(there, candidate({ category: 'duplicate', decision: 'discarded' }), 'pending')).toEqual(
      counts,
    );
  });
});

describe('a bulk update in progress', () => {
  it('counts as running with its stage and progress text', () => {
    const job = { status: 'review', stage: 'Updating the decisions' };
    expect(isRunning(job)).toBe(true);
    expect(progressText(job)).toBe('Updating the decisions');
    expect(isRunning({ status: 'review', stage: '' })).toBe(false);
  });
});

describe('applyCategory', () => {
  const counts = { attention: 2, clean: 1 };

  it('moves an undecided candidate between categories', () => {
    expect(applyCategory(counts, { decision: 'pending', category: 'attention' }, 'clean')).toEqual({
      attention: 1,
      clean: 2,
    });
  });

  it('leaves the counts alone for a decided candidate or an unchanged category', () => {
    expect(applyCategory(counts, { decision: 'accepted', category: 'attention' }, 'clean')).toBe(counts);
    expect(applyCategory(counts, { decision: 'pending', category: 'clean' }, 'clean')).toBe(counts);
  });
});

describe('shownItem', () => {
  const server = {
    index: 3,
    decision: 'pending',
    category: 'attention',
    errors: { area: 'Set the area.' },
    draft: { area_id: 0, stem: 'Q' },
  };

  it('is the server copy until something changed here', () => {
    expect(shownItem(server)).toBe(server);
  });

  it('shows a decision made here', () => {
    expect(shownItem(server, 'accepted')).toMatchObject({ decision: 'accepted', category: 'attention' });
  });

  it('shows the new area at once and the category and problems once the server answered', () => {
    expect(shownItem(server, undefined, { areaId: 2 })).toMatchObject({
      draft: { area_id: 2, stem: 'Q' },
      category: 'attention',
      errors: { area: 'Set the area.' },
    });
    expect(shownItem(server, undefined, { areaId: 2, category: 'clean', errors: {} })).toMatchObject({
      draft: { area_id: 2 },
      category: 'clean',
      errors: {},
    });
  });
});

describe('interrupted uploads', () => {
  const now = Date.parse('2026-11-04T10:00:00Z');
  const job = (status, updatedAt) => ({ status, updated_at: updatedAt });

  it('is an upload that sent no piece for two minutes', () => {
    expect(isInterrupted(job('uploading', '2026-11-04T09:57:00Z'), now)).toBe(true);
    expect(isInterrupted(job('uploading', '2026-11-04T09:59:00Z'), now)).toBe(false);
    expect(isInterrupted(job('processing', '2026-11-04T09:00:00Z'), now)).toBe(false);
  });

  it('is listed as Interrupted, else with its usual label', () => {
    expect(listedStatus(job('uploading', '2026-11-04T09:00:00Z'), now)).toEqual({
      label: 'Interrupted',
      tone: 'warning',
    });
    expect(listedStatus(job('review', '2026-11-04T09:00:00Z'), now)).toEqual({
      label: 'Ready to review',
      tone: 'primary',
    });
    expect(listedStatus(job('weird', '2026-11-04T09:00:00Z'), now)).toEqual({ label: 'weird', tone: 'neutral' });
  });
});

describe('importStep', () => {
  it('maps every status to one of the four steps', () => {
    const steps = status => importStep({ status });
    expect(
      ['created', 'uploading', 'uploaded', 'processing', 'failed', 'cancelled', 'review', 'committing', 'done'].map(
        steps,
      ),
    ).toEqual(['upload', 'upload', 'details', 'processing', 'processing', 'processing', 'review', 'review', 'review']);
    expect(STEPS.map(step => step.id)).toEqual(['upload', 'details', 'processing', 'review']);
  });
});

describe('megabytesText', () => {
  it('shows one decimal below 10 MB and whole megabytes above', () => {
    expect(megabytesText(4 * 2 ** 20, 8 * 2 ** 20)).toBe('4.0 of 8.0 MB');
    expect(megabytesText(12.4 * 2 ** 20, 480 * 2 ** 20)).toBe('12 of 480 MB');
  });
});

describe('bulkDecision', () => {
  const pending = changes => item({ decision: 'pending', category: 'clean', ...changes });
  it('accepts undecided clean candidates only', () => {
    expect(bulkDecision(pending(), 'accept_clean', THRESHOLDS)).toBe('accepted');
    expect(bulkDecision(pending({ category: 'attention' }), 'accept_clean', THRESHOLDS)).toBeNull();
    expect(bulkDecision(pending({ decision: 'discarded' }), 'accept_clean', THRESHOLDS)).toBeNull();
  });
  it('discards duplicates only when very likely', () => {
    const duplicate = score => pending({ category: 'duplicate', matches: [{ score }] });
    expect(bulkDecision(duplicate(0.95), 'discard_duplicates', THRESHOLDS)).toBe('discarded');
    expect(bulkDecision(duplicate(0.9), 'discard_duplicates', THRESHOLDS)).toBeNull();
    expect(bulkDecision(pending({ category: 'duplicate' }), 'discard_duplicates', THRESHOLDS)).toBeNull();
  });
});

describe('applyBulk', () => {
  it('moves the queued candidates from their category to the decision', () => {
    expect(applyBulk({ pending: 20, clean: 12, accepted: 1 }, 'accept_clean', 12)).toEqual({
      pending: 8,
      clean: 0,
      accepted: 13,
    });
    expect(applyBulk({ pending: 5, duplicate: 3, discarded: 0 }, 'discard_duplicates', 2)).toEqual({
      pending: 3,
      duplicate: 1,
      discarded: 2,
    });
  });
});

describe('belongsToFilter', () => {
  const shown = changes =>
    item({ decision: 'pending', category: 'attention', draft: { type: 'multiple_choice' }, ...changes });
  it('lists undecided candidates under their category only', () => {
    expect(belongsToFilter(shown(), 'attention')).toBe(true);
    expect(belongsToFilter(shown(), 'duplicate')).toBe(false);
    expect(belongsToFilter(shown({ decision: 'accepted' }), 'attention')).toBe(false);
    expect(belongsToFilter(shown({ decision: 'discarded', category: 'duplicate' }), 'duplicate')).toBe(false);
  });
  it('lists decided candidates under their decision', () => {
    expect(belongsToFilter(shown({ decision: 'accepted' }), 'accepted')).toBe(true);
    expect(belongsToFilter(shown({ decision: 'pending' }), 'accepted')).toBe(false);
    expect(belongsToFilter(shown({ decision: 'discarded' }), 'discarded')).toBe(true);
  });
  it('keeps reveal-only candidates in their tab while undecided or to add', () => {
    const reveal = changes => shown({ draft: { type: 'answer_reveal' }, ...changes });
    expect(belongsToFilter(reveal(), 'reveal')).toBe(true);
    expect(belongsToFilter(reveal({ decision: 'accepted' }), 'reveal')).toBe(true);
    expect(belongsToFilter(reveal({ decision: 'discarded' }), 'reveal')).toBe(false);
    expect(belongsToFilter(shown(), 'reveal')).toBe(false);
  });
});

describe('incomplete questions', () => {
  const discarded = item({ decision: 'discarded', check: 'The answer is missing.' });
  it('belong to the incomplete tab until they are added', () => {
    expect(belongsToFilter(discarded, 'incomplete')).toBe(true);
    expect(belongsToFilter({ ...discarded, decision: 'pending' }, 'incomplete')).toBe(true);
    expect(belongsToFilter({ ...discarded, decision: 'added' }, 'incomplete')).toBe(false);
    expect(belongsToFilter(item({ decision: 'discarded' }), 'incomplete')).toBe(false);
  });
  it('show the reason first', () => {
    expect(issueChips(discarded, THRESHOLDS)[0]).toEqual({
      text: 'Discarded: The answer is missing.',
      tone: 'warning',
    });
  });
});

describe('examLabel', () => {
  it('names the chosen exam, the proposed one or none', () => {
    expect(examLabel({ exam: 'az-900' })).toBe('Exam az-900');
    expect(examLabel({ exam: '', new_exam: { code: 'XYZ-1' } })).toBe('New exam XYZ-1');
    expect(examLabel({ exam: '' })).toBe('No exam chosen yet');
  });
  it('adds the new provider only when asked', () => {
    const job = { exam: '', new_exam: { code: 'XYZ-1', provider_name: 'Acme' } };
    expect(examLabel(job)).toBe('New exam XYZ-1');
    expect(examLabel(job, { withProvider: true })).toBe('New exam XYZ-1 (new provider Acme)');
  });
});

describe('isBudgetPause', () => {
  it('is true only for a failed import that stopped on the budget', () => {
    expect(isBudgetPause({ status: 'failed', reason: 'budget' })).toBe(true);
    expect(isBudgetPause({ status: 'failed', reason: '' })).toBe(false);
    expect(isBudgetPause({ status: 'processing', reason: 'budget' })).toBe(false);
  });
});
