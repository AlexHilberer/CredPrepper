import { formatDateTime, pluralize } from '../../shared/lib/format.js';
import { MAX_TEXT } from '../../domain/question/flags.js';

const time = isoText => {
  const value = Date.parse(isoText ?? '');
  return Number.isNaN(value) ? 0 : value;
};

/** When something last happened on a flag: a message, the decision or the flag itself. */
export const lastActivityAt = flag =>
  [flag.created_at, flag.resolved_at, ...(flag.messages ?? []).map(message => message.at)].reduce(
    (latest, at) => (time(at) > time(latest) ? at : latest),
    flag.created_at,
  );

/** One short line for the overview: the message count and the last activity. */
export function activityText(flag) {
  const count = (flag.messages ?? []).length;
  const when = formatDateTime(lastActivityAt(flag));
  return count ? `${pluralize(count, 'message')} · last activity ${when}` : `No messages yet · flagged ${when}`;
}

const attention = flag => (!flag.seen ? 0 : flag.status === 'open' ? 1 : 2);

/** New answers first, then open flags, then settled ones; the latest activity first within each. */
export const sortFlags = flags =>
  [...flags].sort((a, b) => attention(a) - attention(b) || time(lastActivityAt(b)) - time(lastActivityAt(a)));

/** The overview's sections: new answers, flags still open, and answered ones (empty sections left out). */
export function groupFlags(flags) {
  const sorted = sortFlags(flags);
  return [
    { key: 'new', title: 'New answers', items: sorted.filter(flag => !flag.seen) },
    { key: 'open', title: 'Open', items: sorted.filter(flag => flag.seen && flag.status === 'open') },
    { key: 'answered', title: 'Answered', items: sorted.filter(flag => flag.seen && flag.status !== 'open') },
  ].filter(group => group.items.length > 0);
}

/** An error text for a message, empty when it can be sent. */
export function validateMessage(text) {
  const length = text.trim().length;
  if (!length) return 'Write a message first.';
  return length > MAX_TEXT ? `Keep it under ${MAX_TEXT} characters.` : '';
}

/**
 * The conversation of a flag as entries for display: the appeal first, the messages, then the decision.
 * `isOwner` says whose side "mine" is, so the viewer's own entries can sit on one side.
 */
export function buildThread(flag, { isOwner }) {
  const viewerRole = isOwner ? 'user' : 'maintainer';
  const author = (role, username) => (role === 'user' && isOwner ? 'You' : username || 'Maintainer');
  const entries = [
    {
      key: 'appeal',
      type: 'appeal',
      role: 'user',
      author: author('user', flag.username),
      text: flag.reason,
      at: flag.created_at,
      isEdited: Boolean(flag.edited_at),
    },
    ...(flag.messages ?? []).map(message => ({
      key: message.id,
      type: 'message',
      role: message.role,
      author: author(message.role, message.username),
      text: message.text,
      at: message.at,
    })),
  ].map(entry => ({ ...entry, isMine: entry.role === viewerRole }));
  if (flag.status === 'open') return { entries, decision: null };
  const lastMaintainer = [...(flag.messages ?? [])].reverse().find(message => message.role === 'maintainer');
  return {
    entries,
    decision: {
      isAccepted: flag.status === 'accepted',
      by: flag.resolved_by || lastMaintainer?.username || '',
      at: flag.resolved_at,
      isRetired: Boolean(flag.retired_question),
    },
  };
}

/** The message of a failed load of a flag, clearer for the two cases a person can run into. */
export function loadFailure(error) {
  if (error?.status === 404) return 'This flag does not exist any more. It may have been withdrawn.';
  if (error?.status === 403) return 'You can only open your own flags, or flags of exams you maintain.';
  return error?.message ?? '';
}
