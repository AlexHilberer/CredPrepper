import { describe, expect, it } from 'vitest';
import { nextTabIndex } from './tabKeys.js';

describe('nextTabIndex', () => {
  it('wraps around with the arrow keys', () => {
    expect(nextTabIndex('ArrowRight', 3, 4)).toBe(0);
    expect(nextTabIndex('ArrowLeft', 0, 4)).toBe(3);
    expect(nextTabIndex('ArrowRight', 1, 4)).toBe(2);
  });

  it('jumps to the ends', () => {
    expect(nextTabIndex('Home', 2, 4)).toBe(0);
    expect(nextTabIndex('End', 0, 4)).toBe(3);
  });

  it('ignores other keys', () => {
    expect(nextTabIndex('Enter', 0, 4)).toBeNull();
  });
});
