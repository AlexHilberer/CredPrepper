import { describe, expect, it } from 'vitest';
import { ageLabel, requestStatus, sizeLabel, stampLabel } from './backupFormat.js';

describe('sizeLabel', () => {
  it('uses the unit that keeps the number short', () => {
    expect(sizeLabel(0)).toBe('0 B');
    expect(sizeLabel(999)).toBe('999 B');
    expect(sizeLabel(812_000)).toBe('812 KB');
    expect(sizeLabel(4_200_000)).toBe('4.2 MB');
    expect(sizeLabel(1_300_000_000)).toBe('1.3 GB');
  });

  it('is empty for a missing or negative size', () => {
    expect(sizeLabel(undefined)).toBe('');
    expect(sizeLabel(-1)).toBe('');
  });
});

describe('stampLabel', () => {
  it('formats a stamp and leaves other text alone', () => {
    expect(stampLabel('20261117T131800Z')).toBe('2026-11-17 13:18 UTC');
    expect(stampLabel('odd')).toBe('odd');
  });
});

describe('ageLabel', () => {
  const now = Date.parse('2026-11-17T12:00:00Z');
  it('names minutes, hours and days', () => {
    expect(ageLabel('2026-11-17T11:59:40Z', now)).toBe('just now');
    expect(ageLabel('2026-11-17T11:59:00Z', now)).toBe('1 minute ago');
    expect(ageLabel('2026-11-17T09:00:00Z', now)).toBe('3 hours ago');
    expect(ageLabel('2026-11-15T12:00:00Z', now)).toBe('2 days ago');
    expect(ageLabel('nope', now)).toBe('');
  });
});

describe('requestStatus', () => {
  it('has no status without a request', () => expect(requestStatus(null)).toBeNull());

  it('is active while queued or running', () => {
    expect(requestStatus({ status: 'queued' })).toMatchObject({
      isActive: true,
      text: expect.stringContaining('Waiting'),
    });
    expect(requestStatus({ status: 'running' })).toMatchObject({ isActive: true, text: 'Backing up…' });
  });

  it('reports a finished, failed or deleted backup', () => {
    expect(requestStatus({ status: 'done', stamp: '20261117T131800Z' }).text).toBe(
      'Backup 2026-11-17 13:18 UTC finished',
    );
    expect(requestStatus({ status: 'done', stamp: '20261117T131800Z', archive_missing: true }).text).toBe(
      'That backup was deleted',
    );
    expect(requestStatus({ status: 'failed', error: 'Disk full' })).toMatchObject({
      tone: 'danger',
      text: 'Disk full',
      isActive: false,
    });
  });
});
