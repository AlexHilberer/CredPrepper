import { describe, expect, it } from 'vitest';
import { readBadges } from './badges.js';

describe('readBadges', () => {
  it('prefers the badges answer', () => {
    expect(readBadges({ flag_review_count: 2, unseen_flags: 1 }, { flag_review_count: 9, unseen_flags: 9 })).toEqual({
      flagReviewCount: 2,
      unseenFlags: 1,
    });
  });

  it('falls back to the user, then to zero', () => {
    expect(readBadges(null, { flag_review_count: 4, unseen_flags: 3 })).toEqual({ flagReviewCount: 4, unseenFlags: 3 });
    expect(readBadges(null, {})).toEqual({ flagReviewCount: 0, unseenFlags: 0 });
    expect(readBadges(undefined, null)).toEqual({ flagReviewCount: 0, unseenFlags: 0 });
  });

  it('keeps a real zero from the badges answer', () => {
    expect(readBadges({ flag_review_count: 0, unseen_flags: 0 }, { flag_review_count: 5, unseen_flags: 5 })).toEqual({
      flagReviewCount: 0,
      unseenFlags: 0,
    });
  });
});
