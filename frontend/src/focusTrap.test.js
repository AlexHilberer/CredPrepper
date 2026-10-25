import { describe, expect, it } from 'vitest';
import { trapTarget } from './focusTrap.js';

describe('trapTarget', () => {
  it('wraps from the last element to the first and back', () => {
    expect(trapTarget(2, 3, false)).toBe(0);
    expect(trapTarget(0, 3, true)).toBe(2);
  });

  it('pulls focus in when it is outside the dialog', () => {
    expect(trapTarget(-1, 3, true)).toBe(2);
  });

  it('lets the browser move inside the dialog', () => {
    expect(trapTarget(1, 3, false)).toBeNull();
    expect(trapTarget(1, 3, true)).toBeNull();
  });

  it('keeps focus on the dialog itself when nothing inside can take it', () => {
    expect(trapTarget(-1, 0, false)).toBe(-1);
  });
});
