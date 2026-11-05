import { describe, expect, it } from 'vitest';
import { nameFromPrincipal } from './swaAuth.js';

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
