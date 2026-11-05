import { describe, expect, it, vi } from 'vitest';
import { isRetryable, retryDelay, uploadPieces } from './uploadPieces.js';

const file = new Blob(['abcdefghij']);
const noWait = { sleep: async () => {} };

describe('uploadPieces', () => {
  it('sends every piece in order and reports bytes sent', async () => {
    const sent = [];
    const progress = [];
    const count = await uploadPieces(file, {
      pieceSize: 4,
      send: async (index, piece) => sent.push([index, piece.size]),
      onProgress: value => progress.push(value),
      ...noWait,
    });
    expect(count).toBe(3);
    expect(sent).toEqual([
      [0, 4],
      [1, 4],
      [2, 2],
    ]);
    expect(progress).toEqual([
      { sent: 4, total: 10 },
      { sent: 8, total: 10 },
      { sent: 10, total: 10 },
    ]);
  });

  it('retries a failed piece with growing pauses and then gives up', async () => {
    const pauses = [];
    const sleep = async milliseconds => pauses.push(milliseconds);
    const flaky = vi
      .fn()
      .mockRejectedValueOnce(new Error('network'))
      .mockRejectedValueOnce(Object.assign(new Error('busy'), { status: 503 }))
      .mockResolvedValue();
    await uploadPieces(file, { pieceSize: 20, send: flaky, sleep });
    expect(flaky).toHaveBeenCalledTimes(3);
    expect(pauses).toEqual([1000, 2000]);
    const down = vi.fn().mockRejectedValue(new Error('down'));
    pauses.length = 0;
    await expect(uploadPieces(file, { pieceSize: 20, send: down, sleep })).rejects.toThrow('down');
    expect(down).toHaveBeenCalledTimes(6);
    expect(pauses).toEqual([1000, 2000, 4000, 8000, 16000]);
  });

  it('does not retry a refusal and stops when cancelled', async () => {
    for (const status of [400, 401, 404, 413]) {
      const refused = vi.fn().mockRejectedValue(Object.assign(new Error('no'), { status }));
      await expect(uploadPieces(file, { pieceSize: 20, send: refused, ...noWait })).rejects.toThrow('no');
      expect(refused).toHaveBeenCalledTimes(1);
    }
    await expect(
      uploadPieces(file, { pieceSize: 4, send: async () => {}, isCancelled: () => true, ...noWait }),
    ).rejects.toThrow('cancelled');
  });

  it('stops waiting to retry when cancelled meanwhile', async () => {
    let cancelled = false;
    const send = vi.fn().mockRejectedValue(new Error('network'));
    await expect(
      uploadPieces(file, {
        pieceSize: 20,
        send,
        isCancelled: () => cancelled,
        sleep: async () => {
          cancelled = true;
        },
      }),
    ).rejects.toThrow('cancelled');
    expect(send).toHaveBeenCalledTimes(1);
  });
});

describe('retry rules', () => {
  it('caps the pause at 16 seconds', () => {
    expect([1, 2, 3, 4, 5, 6, 9].map(retryDelay)).toEqual([1000, 2000, 4000, 8000, 16000, 16000, 16000]);
  });

  it('retries only what waiting can fix', () => {
    expect([undefined, 429, 500, 503].map(status => isRetryable({ status }))).toEqual([true, true, true, true]);
    expect([400, 401, 403, 404, 413].map(status => isRetryable({ status }))).toEqual([
      false,
      false,
      false,
      false,
      false,
    ]);
  });
});
