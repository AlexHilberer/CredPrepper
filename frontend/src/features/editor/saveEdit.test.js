import { describe, expect, it, vi } from 'vitest';
import { saveEdit } from './saveEdit.js';

describe('saveEdit', () => {
  it('sends the version of the earlier save when setting to unverified failed the first time', async () => {
    const updateQuestion = vi.fn(async (_id, _submission, version) => ({ number: 3, version: `${version}+` }));
    const unverifyQuestion = vi.fn().mockRejectedValueOnce(new Error('busy')).mockResolvedValue({});
    const client = { updateQuestion, unverifyQuestion };
    const known = { version: 'v1' };
    await expect(saveEdit(client, 'a.3', {}, known, true)).rejects.toThrow('busy');
    await saveEdit(client, 'a.3', {}, known, true);
    expect(updateQuestion.mock.calls.map(call => call[2])).toEqual(['v1', 'v1+']);
    expect(unverifyQuestion).toHaveBeenLastCalledWith('a.3', 'v1++');
  });

  it('leaves a plain save as it is', async () => {
    const client = { updateQuestion: async () => ({ version: 'v2' }), unverifyQuestion: vi.fn() };
    await saveEdit(client, 'a.3', {}, { version: 'v1' }, false);
    expect(client.unverifyQuestion).not.toHaveBeenCalled();
  });
});
