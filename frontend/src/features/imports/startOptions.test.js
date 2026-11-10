import { describe, expect, it } from 'vitest';
import { emptyChoice } from './examChoice.js';
import { emptyOptions, startBody, startWarning } from './startOptions.js';

const choice = { ...emptyChoice(), exam: 'AZ-900' };

describe('startBody', () => {
  it('adds nothing when no option is ticked', () => {
    expect(startBody(choice, emptyOptions(), true)).not.toHaveProperty('auto_approve');
    expect(startBody(choice, emptyOptions(), true)).not.toHaveProperty('mode');
  });
  it('sends the ticked options of an admin', () => {
    const body = startBody(choice, { autoApprove: true, replace: true }, true);
    expect(body).toMatchObject({ auto_approve: true, mode: 'replace' });
  });
  it('never sends them for a non-admin', () => {
    const body = startBody(choice, { autoApprove: true, replace: true }, false);
    expect(body).not.toHaveProperty('auto_approve');
    expect(body).not.toHaveProperty('mode');
  });
});

describe('startWarning', () => {
  it('is null without options', () => {
    expect(startWarning(emptyOptions(), 'AZ-900')).toBeNull();
  });
  it('names what each option does', () => {
    expect(startWarning({ autoApprove: true, replace: false })).toMatch(/without a review/);
    expect(startWarning({ autoApprove: false, replace: true }, 'AZ-900')).toMatch(/AZ-900 are replaced/);
    expect(startWarning({ autoApprove: true, replace: true })).toMatch(/replaced.*|without a review/);
  });
});
