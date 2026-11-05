import { describe, expect, it } from 'vitest';
import { examsToQueue, finishedMessage, initialRebuild, rebuildProgress, rebuildReducer } from './rebuildProgress.js';

const rows = [
  { slug: 'a', variants: [{ state: 'ready' }, { state: 'ready' }] },
  { slug: 'b', variants: [{ state: 'ready' }, { state: 'outdated' }] },
  { slug: 'c', variants: [{ state: 'failed' }] },
  { slug: 'd', variants: [{ state: 'building' }] },
];

describe('examsToQueue', () => {
  it('queues every exam for a full rebuild', () => {
    expect(examsToQueue(rows, 'all')).toEqual(['a', 'b', 'c', 'd']);
  });

  it('queues only exams with outdated, missing or failed PDFs otherwise', () => {
    expect(examsToQueue(rows, 'outdated')).toEqual(['b', 'c']);
  });

  it('queues just the named exam', () => {
    expect(examsToQueue(rows, 'all', 'c')).toEqual(['c']);
    expect(examsToQueue(rows, 'outdated', 'zzz')).toEqual([]);
  });
});

describe('rebuildProgress', () => {
  it('reports the share already built', () => {
    expect(rebuildProgress(200, 50)).toEqual({ total: 200, done: 150, percent: 75, isRunning: true });
  });

  it('is finished when nothing is left and never goes negative', () => {
    expect(rebuildProgress(10, 0)).toEqual({ total: 10, done: 10, percent: 100, isRunning: false });
    expect(rebuildProgress(0, 5)).toEqual({ total: 5, done: 0, percent: 0, isRunning: true });
    expect(rebuildProgress(0, 0)).toEqual({ total: 0, done: 0, percent: 0, isRunning: false });
  });
});

describe('rebuildReducer', () => {
  const run = (...actions) => actions.reduce(rebuildReducer, initialRebuild);

  it('keeps counting queued PDFs while the list still shows building ones', () => {
    const state = run(
      { type: 'queue-started', total: 2 },
      { type: 'queue-step', done: 1, queued: 30 },
      { type: 'queue-step', done: 2, queued: 12 },
      { type: 'queue-ended' },
      { type: 'refetched', building: 25, failed: 0 },
    );
    expect(state).toMatchObject({ queued: 42, queue: null, finished: null });
  });

  it('is not finished by a refetch while queuing is still going', () => {
    const state = run(
      { type: 'queue-started', total: 1 },
      { type: 'queue-step', done: 0, queued: 5 },
      { type: 'refetched', building: 0, failed: 0 },
    );
    expect(state.finished).toBeNull();
    expect(state.queued).toBe(5);
  });

  it('finishes only when a refetch after queuing shows nothing building, then forgets the total', () => {
    const state = run(
      { type: 'queue-started', total: 1 },
      { type: 'queue-step', done: 1, queued: 5 },
      { type: 'queue-ended' },
      { type: 'refetched', building: 0, failed: 2 },
    );
    expect(state).toEqual({ queued: 0, queue: null, finished: { failed: 2 } });
  });

  it('has nothing to finish when nothing was queued', () => {
    expect(run({ type: 'refetched', building: 0, failed: 0 })).toEqual(initialRebuild);
  });

  it('counts a single build and clears the old message', () => {
    const state = run({ type: 'one-queued' });
    expect(state.queued).toBe(1);
    expect(rebuildReducer({ ...state, finished: { failed: 0 } }, { type: 'one-queued' }).finished).toBeNull();
  });
});

describe('finishedMessage', () => {
  it('says whether anything failed', () => {
    expect(finishedMessage({ failed: 0 })).toBe('Finished. Every PDF is up to date.');
    expect(finishedMessage({ failed: 1 })).toMatch('1 PDF is in a failed state');
    expect(finishedMessage({ failed: 3 })).toMatch('3 PDFs are');
  });
});
