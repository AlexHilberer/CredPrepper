import { describe, expect, it } from 'vitest';
import { clampShift } from './clampShift.js';

describe('clampShift', () => {
  it('moves a box back inside the screen', () => {
    expect(clampShift(-20, 200, 320)).toBe(28);
    expect(clampShift(100, 340, 320)).toBe(-28);
    expect(clampShift(20, 200, 320)).toBe(0);
  });
});
