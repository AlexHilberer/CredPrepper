import { describe, expect, it } from 'vitest';
import { clampShift, opensAbove } from './clampShift.js';

describe('clampShift', () => {
  it('moves a box back inside the screen', () => {
    expect(clampShift(-20, 200, 320)).toBe(28);
    expect(clampShift(100, 340, 320)).toBe(-28);
    expect(clampShift(20, 200, 320)).toBe(0);
  });
});

describe('opensAbove', () => {
  it('flips a popover that runs off the bottom when there is room above the button', () => {
    expect(opensAbove({ buttonTop: 500, height: 100, bottom: 640, viewHeight: 700 })).toBe(false);
    expect(opensAbove({ buttonTop: 500, height: 100, bottom: 790, viewHeight: 700 })).toBe(true);
  });

  it('stays below when it would not fit above either', () => {
    expect(opensAbove({ buttonTop: 60, height: 100, bottom: 790, viewHeight: 700 })).toBe(false);
  });
});
