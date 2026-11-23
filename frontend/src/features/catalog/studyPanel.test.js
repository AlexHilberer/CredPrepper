import { describe, expect, it } from 'vitest';
import { modeUrl } from './studyPanel.js';

describe('modeUrl', () => {
  it('opens a mode, with the filter in the query', () => {
    expect(modeUrl('/ms/az-900', 'practice')).toBe('/ms/az-900/questions');
    expect(modeUrl('/ms/az-900', 'cards', { memory: ['poor'] })).toBe('/ms/az-900/cards?memory=poor');
    expect(modeUrl('/ms/az-900', 'exam', { tag: ['vnet'], marked: ['1'] })).toBe('/ms/az-900/exam?tag=vnet&marked=1');
  });
});
