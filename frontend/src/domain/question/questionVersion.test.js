import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../../shared/lib/api.js';

function answer(status = 200, body = {}) {
  return vi.fn(async () => new Response(status === 204 ? null : JSON.stringify(body), { status }));
}

describe('question versions', () => {
  beforeEach(() => vi.stubGlobal('document', { cookie: '' }));
  afterEach(() => vi.unstubAllGlobals());

  it('sends the version the person saw as If-Match on every question write', async () => {
    const fetchMock = answer(200, { id: 'a.1' });
    vi.stubGlobal('fetch', fetchMock);
    await api.updateQuestion('a.1', {}, 'W/"v1"');
    await api.verifyQuestion('a.1', 'W/"v2"');
    await api.retireQuestion('a.1', true, 'why', 'W/"v3"');
    await api.acceptProblem('a.1', 'no_area', true, 'W/"v4"');
    expect(fetchMock.mock.calls.map(([, options]) => options.headers['If-Match'])).toEqual([
      'W/"v1"',
      'W/"v2"',
      'W/"v3"',
      'W/"v4"',
    ]);
  });

  it('sends no header when the version is unknown, and a refusal reads as a 409 with the reason', async () => {
    const fetchMock = answer(409, { detail: 'This question was changed by someone else.' });
    vi.stubGlobal('fetch', fetchMock);
    await expect(api.updateQuestion('a.1', {})).rejects.toMatchObject({
      status: 409,
      message: 'This question was changed by someone else.',
    });
    expect(fetchMock.mock.calls[0][1].headers).not.toHaveProperty('If-Match');
  });
});
