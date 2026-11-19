import { describe, expect, it } from 'vitest';
import { nameFromPrincipal, readEdgeSignIn } from './swaAuth.js';

describe('nameFromPrincipal', () => {
  it('reads the name claim', () => {
    const payload = {
      clientPrincipal: {
        userDetails: 'ada@example.com',
        claims: [
          { typ: 'email', val: 'ada@example.com' },
          { typ: 'name', val: ' Ada Lovelace ' },
        ],
      },
    };
    expect(nameFromPrincipal(payload)).toBe('Ada Lovelace');
  });

  it('is empty when the person is signed out or has no name', () => {
    expect(nameFromPrincipal({ clientPrincipal: null })).toBe('');
    expect(nameFromPrincipal({ clientPrincipal: { claims: [] } })).toBe('');
    expect(nameFromPrincipal(undefined)).toBe('');
  });
});

const answer =
  (body, ok = true) =>
  async () => ({ ok, json: async () => body });

describe('readEdgeSignIn', () => {
  it('says signed-out when the platform knows nobody', async () => {
    expect(await readEdgeSignIn(answer({ clientPrincipal: null }))).toEqual({ state: 'signed-out', name: '' });
  });

  it('says signed-in with the name', async () => {
    const payload = { clientPrincipal: { claims: [{ typ: 'name', val: 'Ada' }] } };
    expect(await readEdgeSignIn(answer(payload))).toEqual({ state: 'signed-in', name: 'Ada' });
  });

  it('does not know when this is not Static Web Apps', async () => {
    const unknown = { state: 'unknown', name: '' };
    expect(await readEdgeSignIn(answer({}, false))).toEqual(unknown);
    expect(
      await readEdgeSignIn(async () => ({ ok: true, json: async () => Promise.reject(new Error('html')) })),
    ).toEqual(unknown);
    expect(await readEdgeSignIn(answer({ something: 'else' }))).toEqual(unknown);
    expect(await readEdgeSignIn(async () => Promise.reject(new Error('offline')))).toEqual(unknown);
  });

  it('gives up after the time limit', async () => {
    const hangs = (_path, { signal }) =>
      new Promise((_resolve, reject) => signal.addEventListener('abort', () => reject(new Error('aborted'))));
    expect(await readEdgeSignIn(hangs, 5)).toEqual({ state: 'unknown', name: '' });
  });
});
