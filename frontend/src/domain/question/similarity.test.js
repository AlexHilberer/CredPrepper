import { describe, expect, it } from 'vitest';
import { emptyDraft } from './draftConvert.js';
import {
  compareChoices,
  compareCue,
  DEFAULT_THRESHOLDS,
  INITIAL_SIMILAR_STATE,
  isSearchable,
  matchBand,
  matchLabel,
  similarReducer,
  similarityBody,
  similarityKey,
  strongMatch,
} from './similarity.js';

const draft = { ...emptyDraft(), stem: 'Which service stores blobs?', areaId: '3', explanation: 'because' };

describe('similarityBody', () => {
  it('carries type, stem, answer text and payload', () => {
    const body = similarityBody(draft, 7);
    expect(Object.keys(body).sort()).toEqual(['answer_text', 'exclude_number', 'panel_id', 'payload', 'stem', 'type']);
    expect(body.stem).toBe('Which service stores blobs?');
    expect(body.payload.choices).toHaveLength(4);
  });

  it('leaves out exclude_number for a new question', () => {
    expect(similarityBody(draft)).not.toHaveProperty('exclude_number');
  });
});

describe('similarity within a case study or scenario', () => {
  it('sends the chosen existing panel, or nothing for standalone and new panels', () => {
    expect(similarityBody({ ...draft, panelMode: 'existing', panelId: 'abc123' }).panel_id).toBe('abc123');
    expect(similarityBody({ ...draft, panelMode: 'none', panelId: 'abc123' }).panel_id).toBe('');
    expect(similarityBody({ ...draft, panelMode: 'new', panelId: '' }).panel_id).toBe('');
  });

  it('searches again when the panel changes and not at all for a panel that is still being written', () => {
    const a = similarityKey(similarityBody({ ...draft, panelMode: 'existing', panelId: 'a' }));
    const b = similarityKey(similarityBody({ ...draft, panelMode: 'existing', panelId: 'b' }));
    expect(a).not.toBe(b);
    const longStem = { ...draft, stem: 'A question that is long enough to be searched for' };
    expect(isSearchable(similarityBody(longStem), longStem)).toBe(true);
    expect(isSearchable(similarityBody({ ...longStem, panelMode: 'new' }), { ...longStem, panelMode: 'new' })).toBe(
      false,
    );
  });
});

describe('similarityKey', () => {
  it('ignores area, explanation and the text of a new panel', () => {
    const other = {
      ...draft,
      areaId: '9',
      explanation: 'else',
      panelMode: 'new',
      newPanel: { kind: 'scenario', title: 'x', markdown: 'y' },
    };
    expect(similarityKey(similarityBody(other))).toBe(similarityKey(similarityBody(draft)));
  });

  it('changes with the stem, the answers and the type', () => {
    const key = similarityKey(similarityBody(draft));
    expect(similarityKey(similarityBody({ ...draft, stem: 'Another stem entirely' }))).not.toBe(key);
    expect(
      similarityKey(similarityBody({ ...draft, choices: draft.choices.map(choice => ({ ...choice, text: 'x' })) })),
    ).not.toBe(key);
    expect(similarityKey(similarityBody({ ...draft, type: 'statements' }))).not.toBe(key);
  });
});

describe('isSearchable', () => {
  it('needs 15 characters of trimmed stem', () => {
    expect(isSearchable({ stem: '   short   ' })).toBe(false);
    expect(isSearchable({ stem: 'x'.repeat(15) })).toBe(true);
  });
});

describe('matchBand and matchLabel', () => {
  it('marks scores at the strong threshold', () => {
    expect(matchBand(0.9, DEFAULT_THRESHOLDS)).toBe('similar');
    expect(matchBand(0.93, DEFAULT_THRESHOLDS)).toBe('strong');
    expect(matchLabel(0.912, DEFAULT_THRESHOLDS)).toBe('91% match');
    expect(matchLabel(0.95, DEFAULT_THRESHOLDS)).toBe('95% · Very likely a duplicate');
  });
});

describe('strongMatch', () => {
  const ready = results => ({ status: 'ready', results, thresholds: DEFAULT_THRESHOLDS });
  it('returns the best strong match only', () => {
    expect(strongMatch(ready([{ score: 0.9 }]))).toBeNull();
    expect(
      strongMatch(
        ready([
          { score: 0.94, id: 'a' },
          { score: 0.97, id: 'b' },
        ]),
      ).id,
    ).toBe('b');
    expect(strongMatch({ ...ready([{ score: 0.99 }]), status: 'checking' })).toBeNull();
  });
});

describe('similarReducer', () => {
  const answer = response => ({ type: 'answer', response });

  it('moves through checking to ready with the server thresholds', () => {
    let state = similarReducer(INITIAL_SIMILAR_STATE, { type: 'checking' });
    expect(state.status).toBe('checking');
    state = similarReducer(
      state,
      answer({ enabled: true, threshold: 0.8, strong_threshold: 0.9, results: [{ score: 0.85 }] }),
    );
    expect(state).toEqual({
      status: 'ready',
      results: [{ score: 0.85 }],
      thresholds: { threshold: 0.8, strong_threshold: 0.9 },
    });
  });

  it('clears results when idle or unavailable', () => {
    const ready = similarReducer(INITIAL_SIMILAR_STATE, answer({ enabled: true, results: [{ score: 0.9 }] }));
    expect(similarReducer(ready, { type: 'idle' }).results).toEqual([]);
    expect(similarReducer(ready, { type: 'unavailable' })).toMatchObject({ status: 'unavailable', results: [] });
  });

  it('keeps the server reason of an unavailable check', () => {
    const state = similarReducer(INITIAL_SIMILAR_STATE, { type: 'unavailable', reason: 'Budget used up.' });
    expect(state.reason).toBe('Budget used up.');
  });

  it('stays disabled once the server says the feature is off', () => {
    const disabled = similarReducer(INITIAL_SIMILAR_STATE, answer({ enabled: false }));
    expect(disabled.status).toBe('disabled');
    expect(similarReducer(disabled, { type: 'checking' })).toBe(disabled);
  });
});

describe('compareChoices', () => {
  const match = (id, score) => ({ score, question: { id } });
  const results = [match('a', 0.86), match('b', 0.95), match('c', 0.9), match('d', 0.88)];

  it('keeps the three best, best first, and shows the best by default', () => {
    const { top, selected } = compareChoices(results);
    expect(top.map(item => item.question.id)).toEqual(['b', 'c', 'd']);
    expect(selected.question.id).toBe('b');
  });

  it('shows the chosen one, and falls back when it is gone or nothing matched', () => {
    expect(compareChoices(results, 'c').selected.question.id).toBe('c');
    expect(compareChoices(results, 'a').selected.question.id).toBe('b');
    expect(compareChoices([], 'x')).toEqual({ top: [], selected: null });
  });
});

describe('compareCue', () => {
  const found = (...scores) => ({
    status: 'ready',
    results: scores.map((score, id) => ({ score, question: { id } })),
    thresholds: DEFAULT_THRESHOLDS,
  });

  it('is quiet until the check is done and when nothing matched', () => {
    expect(compareCue(INITIAL_SIMILAR_STATE)).toEqual({ count: null, level: 'none' });
    expect(compareCue({ ...found(0.9), status: 'checking' })).toEqual({ count: null, level: 'none' });
    expect(compareCue(found())).toEqual({ count: 0, level: 'none' });
  });

  it('counts matches and gets loud only for a very likely duplicate', () => {
    expect(compareCue(found(0.86, 0.9))).toEqual({ count: 2, level: 'similar' });
    expect(compareCue(found(0.86, 0.95))).toEqual({ count: 2, level: 'strong' });
  });
});
