import { describe, expect, it } from 'vitest';
import { chipClass } from './Chip.jsx';

describe('chipClass', () => {
  it('adds the tone class for the tones that have one', () => {
    expect(chipClass('danger')).toBe('chip chip-danger');
    expect(chipClass('primary')).toBe('chip chip-primary');
  });
  it('is the plain chip for neutral, muted and no tone', () => {
    expect(chipClass('neutral')).toBe('chip');
    expect(chipClass('muted')).toBe('chip');
    expect(chipClass(undefined)).toBe('chip');
  });
});
