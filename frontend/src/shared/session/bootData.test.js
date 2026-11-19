import { beforeEach, describe, expect, it, vi } from 'vitest';

const api = { providers: vi.fn(), allExams: vi.fn() };
vi.mock('../lib/api.js', () => ({ api }));

let prefetchStartData;
beforeEach(async () => {
  vi.resetModules();
  api.providers.mockReset().mockResolvedValue([]);
  api.allExams.mockReset().mockResolvedValue([]);
  ({ prefetchStartData } = await import('./bootData.js'));
});

describe('prefetchStartData', () => {
  it('asks for the providers and the exams once, however often it is called', async () => {
    await Promise.all([prefetchStartData(), prefetchStartData()]);
    expect(api.providers).toHaveBeenCalledTimes(1);
    expect(api.allExams).toHaveBeenCalledTimes(1);
  });

  it('settles even when a read fails, so the loading screen cannot hang', async () => {
    api.providers.mockRejectedValue(new Error('down'));
    const results = await prefetchStartData();
    expect(results.map(result => result.status)).toEqual(['rejected', 'fulfilled']);
  });
});
