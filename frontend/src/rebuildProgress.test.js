import { describe, expect, it } from 'vitest';
import { examsToQueue, rebuildProgress } from './rebuildProgress.js';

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
