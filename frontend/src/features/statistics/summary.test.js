import { describe, expect, it } from 'vitest';
import { boxDistribution, modeTiles, percentGood } from './summary.js';

describe('summary', () => {
  it('rounds the share of good answers and handles no answers', () => {
    expect(percentGood([1, 1, 1])).toBe(33);
    expect(percentGood([0, 0, 0])).toBe(0);
  });

  it('builds one tile per mode with bar widths', () => {
    const tiles = modeTiles({ practice: [3, 1, 0] });
    expect(tiles.map(tile => tile.mode)).toEqual(['practice', 'exam', 'cards']);
    expect(tiles[0]).toMatchObject({ good: 3, partial: 1, wrong: 0, total: 4, percent: 75 });
    expect(tiles[0].widths).toEqual({ good: 75, partial: 25, wrong: 0 });
    expect(tiles[1].total).toBe(0);
  });

  it('counts New as the questions without a box', () => {
    const result = boxDistribution({ 1: 1, 2: 2, 3: 3, 4: 5, 5: 0 }, 10);
    expect(Object.fromEntries(result.map(item => [item.value, item.count]))).toEqual({
      new: 6,
      poor: 2,
      medium: 1,
      good: 1,
    });
  });
});
