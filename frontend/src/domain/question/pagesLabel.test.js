import { describe, expect, it } from 'vitest';
import { pagesLabel } from './pagesLabel.js';

describe('pagesLabel', () => {
  it('names one page, joins runs of neighbours and says nothing without pages', () => {
    expect(pagesLabel([12])).toBe('p. 12');
    expect(pagesLabel([13, 12, 14])).toBe('pp. 12–14');
    expect(pagesLabel([4, 7, 8, 4])).toBe('pp. 4, 7–8');
    expect(pagesLabel([])).toBe('');
    expect(pagesLabel()).toBe('');
  });
});
