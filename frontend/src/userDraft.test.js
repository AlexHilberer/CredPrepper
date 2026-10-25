import { describe, expect, it } from 'vitest';
import { isUserChanged } from './userDraft.js';

const user = { role: 'maintainer', maintained_exams: ['a', 'b'] };

describe('isUserChanged', () => {
  it('ignores the order of exams', () => {
    expect(isUserChanged(user, { role: 'maintainer', maintained_exams: ['b', 'a'] })).toBe(false);
  });

  it('sees a different role or exam list', () => {
    expect(isUserChanged(user, { role: 'admin', maintained_exams: ['a', 'b'] })).toBe(true);
    expect(isUserChanged(user, { role: 'maintainer', maintained_exams: ['a'] })).toBe(true);
  });

  it('tolerates a missing exam list', () => {
    expect(isUserChanged({ role: 'user' }, { role: 'user', maintained_exams: [] })).toBe(false);
  });
});
