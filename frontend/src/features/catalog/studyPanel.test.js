import { describe, expect, it } from 'vitest';
import { memoryShares, modeUrl } from './studyPanel.js';

describe('modeUrl', () => {
  it('opens a mode, with the filter in the query', () => {
    expect(modeUrl('/ms/az-900', 'practice')).toBe('/ms/az-900/questions');
    expect(modeUrl('/ms/az-900', 'cards', { memory: ['poor'] })).toBe('/ms/az-900/cards?memory=poor');
    expect(modeUrl('/ms/az-900', 'exam', { tag: ['vnet'], marked: ['1'] })).toBe('/ms/az-900/exam?tag=vnet&marked=1');
  });
});

describe('memoryShares', () => {
  it('gives good, medium and poor as counts and percentages of the total', () => {
    expect(memoryShares({ 1: 5, 2: 4, 3: 3, 4: 1, 5: 2, 6: 0 }, 10)).toEqual([
      { key: 'good', count: 2, percent: 20 },
      { key: 'medium', count: 1, percent: 10 },
      { key: 'poor', count: 2, percent: 20 },
    ]);
    expect(memoryShares({}, 0).map(item => item.percent)).toEqual([0, 0, 0]);
  });
});
