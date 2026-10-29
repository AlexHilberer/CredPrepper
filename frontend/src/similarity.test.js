import { describe, expect, it } from 'vitest';
import { emptyDraft } from './draftConvert.js';
import { DEFAULT_THRESHOLDS, INITIAL_SIMILAR_STATE, isSearchable, matchBand, matchLabel, similarReducer, similarityBody, similarityKey, strongMatch } from './similarity.js';

const draft = { ...emptyDraft(), stem: 'Which service stores blobs?', areaId: '3', explanation: 'because' };

describe('similarityBody', () => {
  it('carries type, stem, answer text and payload', () => {
    const body = similarityBody(draft, 7);
    expect(Object.keys(body).sort()).toEqual(['answer_text', 'exclude_number', 'payload', 'stem', 'type']);
    expect(body.stem).toBe('Which service stores blobs?');
    expect(body.payload.choices).toHaveLength(4);
  });

  it('leaves out exclude_number for a new question', () => {
    expect(similarityBody(draft)).not.toHaveProperty('exclude_number');
  });
});

describe('similarityKey', () => {
  it('ignores area, explanation and panel edits', () => {
    const other = { ...draft, areaId: '9', explanation: 'else', panelMode: 'existing', panelId: '4' };
    expect(similarityKey(similarityBody(other))).toBe(similarityKey(similarityBody(draft)));
  });

  it('changes with the stem, the answers and the type', () => {
    const key = similarityKey(similarityBody(draft));
    expect(similarityKey(similarityBody({ ...draft, stem: 'Another stem entirely' }))).not.toBe(key);
    expect(similarityKey(similarityBody({ ...draft, choices: draft.choices.map(choice => ({ ...choice, text: 'x' })) }))).not.toBe(key);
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
    expect(strongMatch(ready([{ score: 0.94, id: 'a' }, { score: 0.97, id: 'b' }])).id).toBe('b');
    expect(strongMatch({ ...ready([{ score: 0.99 }]), status: 'checking' })).toBeNull();
  });
});

describe('similarReducer', () => {
  const answer = response => ({ type: 'answer', response });

  it('moves through checking to ready with the server thresholds', () => {
    let state = similarReducer(INITIAL_SIMILAR_STATE, { type: 'checking' });
    expect(state.status).toBe('checking');
    state = similarReducer(state, answer({ enabled: true, threshold: 0.8, strong_threshold: 0.9, results: [{ score: 0.85 }] }));
    expect(state).toEqual({ status: 'ready', results: [{ score: 0.85 }], thresholds: { threshold: 0.8, strong_threshold: 0.9 } });
  });

  it('clears results when idle or unavailable', () => {
    const ready = similarReducer(INITIAL_SIMILAR_STATE, answer({ enabled: true, results: [{ score: 0.9 }] }));
    expect(similarReducer(ready, { type: 'idle' }).results).toEqual([]);
    expect(similarReducer(ready, { type: 'unavailable' })).toMatchObject({ status: 'unavailable', results: [] });
  });

  it('stays disabled once the server says the feature is off', () => {
    const disabled = similarReducer(INITIAL_SIMILAR_STATE, answer({ enabled: false }));
    expect(disabled.status).toBe('disabled');
    expect(similarReducer(disabled, { type: 'checking' })).toBe(disabled);
  });
});
