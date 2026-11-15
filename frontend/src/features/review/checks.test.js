import { describe, expect, it } from 'vitest';
import {
  isNewCheck,
  nextRun,
  excerpt,
  safeUrl,
  sortFindings,
  startRun,
  summaryRows,
  verdictChipClass,
  verdictLabel,
} from './checks.js';

describe('verdicts', () => {
  it('speaks plainly and falls back to the raw word', () => {
    expect(verdictLabel('answer_differs')).toBe('Answer differs');
    expect(verdictLabel('new_thing')).toBe('new_thing');
  });

  it('colours by severity', () => {
    expect(verdictChipClass('ok')).toBe('chip chip-success');
    expect(verdictChipClass('answer_differs')).toBe('chip chip-danger');
    expect(verdictChipClass('failed')).toBe('chip');
  });

  it('lists only verdicts with a count, in a fixed order', () => {
    expect(summaryRows({ outdated: 2, ok: 5, failed: 0 })).toEqual([
      ['ok', 5],
      ['outdated', 2],
    ]);
    expect(summaryRows(undefined)).toEqual([]);
  });
});

describe('sortFindings', () => {
  it('puts differing answers first, then by number, without changing the input', () => {
    const input = [
      { number: 1, verdict: 'ambiguous' },
      { number: 9, verdict: 'answer_differs' },
      { number: 3, verdict: 'outdated' },
      { number: 2, verdict: 'answer_differs' },
    ];
    expect(sortFindings(input).map(item => item.number)).toEqual([2, 9, 3, 1]);
    expect(input[0].number).toBe(1);
  });
});

describe('excerpt', () => {
  it('shortens plain text and replaces pictures and tags', () => {
    expect(excerpt('Which  service?\n\n![exhibit](images/a.png) <b>Pick</b> one')).toBe(
      'Which service? [picture] Pick one',
    );
    expect(excerpt('x'.repeat(200), 10)).toBe(`${'x'.repeat(10)}…`);
    expect(excerpt(null)).toBe('');
  });
});

describe('safeUrl', () => {
  it('keeps web addresses and drops anything else', () => {
    expect(safeUrl('https://learn.microsoft.com/a')).toBe('https://learn.microsoft.com/a');
    expect(safeUrl('javascript:alert(1)')).toBeNull();
    expect(safeUrl('not a url')).toBeNull();
  });
});

describe('polling a run', () => {
  const data = checkedSince => ({ checked_since: checkedSince });

  it('keeps running while checks arrive and finishes when every queued question has one', () => {
    let run = startRun(10, 'since');
    run = nextRun(run, data(4));
    expect(run).toMatchObject({ status: 'running', idle: 0 });
    expect(nextRun(run, data(10)).status).toBe('done');
  });

  it('stalls after too many unchanged answers and resets on progress', () => {
    let run = startRun(10, 'since');
    for (let i = 0; i < 2; i += 1) run = nextRun(run, data(0), 3);
    expect(run.status).toBe('running');
    expect(nextRun(run, data(0), 3).status).toBe('stalled');
    expect(nextRun(run, data(1), 3)).toMatchObject({ status: 'running', idle: 0 });
  });
});

describe('isNewCheck', () => {
  it('sees a first check and a later one, not the same one', () => {
    expect(isNewCheck(null, null)).toBe(false);
    expect(isNewCheck(null, { checked_at: 'a' })).toBe(true);
    expect(isNewCheck({ checked_at: 'a' }, { checked_at: 'a' })).toBe(false);
    expect(isNewCheck({ checked_at: 'a' }, { checked_at: 'b' })).toBe(true);
  });
});
