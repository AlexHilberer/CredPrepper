/** The two sidebar counts, from the badges answer, else from the user object, else zero. */
export function readBadges(badges, user) {
  return {
    flagReviewCount: badges?.flag_review_count ?? user?.flag_review_count ?? 0,
    unseenFlags: badges?.unseen_flags ?? user?.unseen_flags ?? 0,
  };
}
