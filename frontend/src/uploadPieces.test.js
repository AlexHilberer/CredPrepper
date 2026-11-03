import { describe, expect, it, vi } from 'vitest';
import { uploadPieces } from './uploadPieces.js';

const file = new Blob(['abcdefghij']);

describe('uploadPieces', () => {
  it('sends every piece in order and reports progress', async () => {
    const sent = [];
    const progress = [];
    const count = await uploadPieces(file, { pieceSize: 4, send: async (index, piece) => sent.push([index, piece.size]), onProgress: value => progress.push(value) });
    expect(count).toBe(3);
    expect(sent).toEqual([[0, 4], [1, 4], [2, 2]]);
    expect(progress.at(-1)).toBe(1);
  });

  it('retries a failed piece and then gives up', async () => {
    const send = vi.fn().mockRejectedValueOnce(new Error('network')).mockResolvedValue();
    await uploadPieces(file, { pieceSize: 20, send });
    expect(send).toHaveBeenCalledTimes(2);
    await expect(uploadPieces(file, { pieceSize: 20, send: vi.fn().mockRejectedValue(new Error('down')) })).rejects.toThrow('down');
  });

  it('does not retry a refusal and stops when cancelled', async () => {
    const refused = vi.fn().mockRejectedValue(Object.assign(new Error('no'), { status: 400 }));
    await expect(uploadPieces(file, { pieceSize: 20, send: refused })).rejects.toThrow('no');
    expect(refused).toHaveBeenCalledTimes(1);
    await expect(uploadPieces(file, { pieceSize: 4, send: async () => {}, isCancelled: () => true })).rejects.toThrow('cancelled');
  });
});
