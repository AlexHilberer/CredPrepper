import { choiceBody } from './examChoice.js';

export const emptyOptions = () => ({ autoApprove: false, replace: false });

/** The extra start fields, sent only when an admin ticked them. */
export const startBody = (choice, options, isAdmin) => ({
  ...choiceBody(choice),
  ...(isAdmin && options.autoApprove ? { auto_approve: true } : {}),
  ...(isAdmin && options.replace ? { mode: 'replace' } : {}),
});

/** What the confirmation dialog says, or null when no option is ticked. */
export function startWarning(options, examCode) {
  const parts = [];
  if (options.autoApprove) parts.push('Every question is accepted without a review, including possible duplicates.');
  if (options.replace)
    parts.push(`The existing questions of ${examCode || 'the exam'} are replaced by the ones in this file.`);
  return parts.length ? parts.join(' ') : null;
}
