import { describe, expect, it } from 'vitest';
import { emptyChoice } from './examChoice.js';
import { emptyOptions, startBody, startWarning } from './startOptions.js';

const choice = { ...emptyChoice(), exam: 'AZ-900' };

describe('only new questions', () => {
  it('is sent for any user when the target is an existing exam', () => {
    expect(startBody(choice, { ...emptyOptions(), onlyNew: true }, false)).toMatchObject({ only_new: true });
  });
  it('is not sent for a new exam', () => {
    const fresh = { ...choice, mode: 'new' };
    expect(startBody(fresh, { ...emptyOptions(), onlyNew: true }, false)).not.toHaveProperty('only_new');
  });
  it('is not sent together with replace', () => {
    const body = startBody(choice, { autoApprove: false, replace: true, onlyNew: true }, true);
    expect(body).toMatchObject({ mode: 'replace' });
    expect(body).not.toHaveProperty('only_new');
  });
  it('needs no confirmation, it only skips questions', () => {
    expect(startWarning({ ...emptyOptions(), onlyNew: true }, 'AZ-900')).toBeNull();
  });
});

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
