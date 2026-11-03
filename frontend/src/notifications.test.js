import { describe, expect, it } from 'vitest';
import { dismissBanner, failureText, lifetimeOf, showBanner, slowText } from './notifications.js';

describe('banners', () => {
  it('adds a banner and replaces the one with the same id in place', () => {
    const first = showBanner([], { id: 1, tone: 'slow', text: 'Working' });
    const both = showBanner(first, { id: 2, tone: 'info', text: 'Other' });
    expect(showBanner(both, { id: 1, tone: 'success', text: 'Done' }).map(item => [item.id, item.tone])).toEqual([[1, 'success'], [2, 'info']]);
  });

  it('falls back to an info banner for an unknown tone and can close a banner', () => {
    const banners = showBanner([], { id: 1, tone: 'loud', text: 'x' });
    expect(banners[0].tone).toBe('info');
    expect(dismissBanner(banners, 1)).toEqual([]);
  });

  it('closes a success by itself and keeps everything else until it is closed', () => {
    expect(lifetimeOf({ tone: 'success' })).toBeGreaterThan(0);
    for (const tone of ['error', 'slow', 'info']) expect(lifetimeOf({ tone })).toBeNull();
  });

  it('words a failure with its reason and a slow action with what it is doing', () => {
    expect(failureText('Adding the questions', new Error('storage is down'))).toBe('Adding the questions failed: storage is down');
    expect(failureText('', null)).toBe('That did not work: Something went wrong. Try again.');
    expect(slowText('Adding the questions')).toMatch(/^Adding the questions is taking longer than usual/);
  });
});
