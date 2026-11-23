import { describe, expect, it } from 'vitest';
import {
  activityText,
  buildThread,
  groupFlags,
  lastActivityAt,
  loadFailure,
  sortFlags,
  validateMessage,
} from './flagThread.js';

const flag = (patch = {}) => ({
  id: 'x.1',
  status: 'open',
  seen: true,
  reason: 'Retired in 2025',
  created_at: '2026-01-01T10:00:00Z',
  resolved_at: null,
  messages: [],
  ...patch,
});

describe('lastActivityAt', () => {
  it('is the latest of the flag date, the messages and the decision', () => {
    expect(lastActivityAt(flag())).toBe('2026-01-01T10:00:00Z');
    const messages = [{ at: '2026-01-03T10:00:00Z' }, { at: '2026-01-02T10:00:00Z' }];
    expect(lastActivityAt(flag({ messages }))).toBe('2026-01-03T10:00:00Z');
    expect(lastActivityAt(flag({ messages, resolved_at: '2026-01-04T10:00:00Z' }))).toBe('2026-01-04T10:00:00Z');
  });
});

describe('activityText', () => {
  it('counts the messages', () => {
    expect(activityText(flag())).toMatch(/^No messages yet/);
    expect(activityText(flag({ messages: [{ at: '2026-01-02T10:00:00Z' }] }))).toMatch(/^1 message · last activity/);
    expect(activityText(flag({ messages: [{ at: 'a' }, { at: 'b' }] }))).toMatch(/^2 messages/);
  });
});

describe('sortFlags', () => {
  it('puts new answers first, then open flags, then settled ones, newest first', () => {
    const settled = flag({ id: 'settled', status: 'denied', resolved_at: '2026-02-01T00:00:00Z' });
    const openOld = flag({ id: 'openOld' });
    const openNew = flag({ id: 'openNew', created_at: '2026-01-05T00:00:00Z' });
    const unseen = flag({ id: 'unseen', seen: false, status: 'accepted', created_at: '2025-12-01T00:00:00Z' });
    expect(sortFlags([settled, openOld, openNew, unseen]).map(item => item.id)).toEqual([
      'unseen',
      'openNew',
      'openOld',
      'settled',
    ]);
  });

  it('does not change the list it is given', () => {
    const list = [flag({ id: 'b' }), flag({ id: 'a', seen: false })];
    sortFlags(list);
    expect(list[0].id).toBe('b');
  });
});

describe('buildThread', () => {
  const messages = [
    { id: 'm1', role: 'maintainer', username: 'mia', text: 'Which service?', at: '2026-01-02T00:00:00Z' },
    { id: 'm2', role: 'user', username: 'sam', text: 'The old one', at: '2026-01-03T00:00:00Z' },
  ];

  it('starts with the appeal and keeps the order of the messages', () => {
    const { entries, decision } = buildThread(flag({ messages, edited_at: '2026-01-01T11:00:00Z' }), { isOwner: true });
    expect(entries.map(entry => entry.key)).toEqual(['appeal', 'm1', 'm2']);
    expect(entries[0]).toMatchObject({ author: 'You', isMine: true, isEdited: true });
    expect(entries[1]).toMatchObject({ author: 'mia', isMine: false });
    expect(entries[2]).toMatchObject({ author: 'You', isMine: true });
    expect(decision).toBeNull();
  });

  it('turns the sides around for a maintainer and names the flagger', () => {
    const { entries } = buildThread(flag({ messages, username: 'sam' }), { isOwner: false });
    expect(entries[0]).toMatchObject({ author: 'sam', isMine: false });
    expect(entries[1].isMine).toBe(true);
  });

  it('ends with the decision of a settled flag', () => {
    const settled = flag({ status: 'accepted', retired_question: true, resolved_at: '2026-01-05T00:00:00Z', messages });
    expect(buildThread(settled, { isOwner: true }).decision).toEqual({
      isAccepted: true,
      by: 'mia',
      at: '2026-01-05T00:00:00Z',
      isRetired: true,
    });
    expect(buildThread(flag({ status: 'denied', resolved_by: 'al' }), { isOwner: true }).decision.by).toBe('al');
  });
});

describe('validateMessage', () => {
  it('needs 1 to 2000 characters', () => {
    expect(validateMessage('  ')).not.toBe('');
    expect(validateMessage('ok')).toBe('');
    expect(validateMessage('x'.repeat(2001))).not.toBe('');
  });
});

describe('loadFailure', () => {
  it('explains a missing or forbidden flag', () => {
    expect(loadFailure({ status: 404 })).toMatch(/does not exist/);
    expect(loadFailure({ status: 403 })).toMatch(/only open your own/);
    expect(loadFailure(new Error('Boom'))).toBe('Boom');
  });
});

describe('groupFlags', () => {
  it('splits the flags into new answers, open and answered, leaving out empty sections', () => {
    const groups = groupFlags([
      flag({ id: 'a', status: 'denied' }),
      flag({ id: 'b', seen: false, status: 'accepted' }),
      flag({ id: 'c' }),
    ]);
    expect(groups.map(group => [group.key, group.items.map(item => item.id)])).toEqual([
      ['new', ['b']],
      ['open', ['c']],
      ['answered', ['a']],
    ]);
    expect(groupFlags([flag({ id: 'd' })]).map(group => group.key)).toEqual(['open']);
    expect(groupFlags([])).toEqual([]);
  });
});
