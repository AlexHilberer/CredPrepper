import { describe, expect, it } from 'vitest';
import { niceMax } from './chartScale.js';

describe('niceMax', () => {
  it('keeps a minimum of four so empty weeks still get an axis', () => {
    expect(niceMax(0)).toBe(4);
    expect(niceMax(3)).toBe(4);
  });

  it('rounds up to four even steps', () => {
    expect(niceMax(5)).toBe(8);
    expect(niceMax(9)).toBe(20);
    expect(niceMax(37)).toBe(40);
    expect(niceMax(41)).toBe(80);
    expect(niceMax(400)).toBe(400);
  });
});
