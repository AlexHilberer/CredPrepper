import { describe, expect, it } from 'vitest';
import { moveItem } from './dragDrop.js';

describe('moveItem', () => {
  it('places an item from the pool into an empty slot', () => {
    expect(moveItem({}, { item: 'A' }, 'one', false)).toEqual({ one: 'A' });
  });

  it('moves a non-reusable item out of its previous slot', () => {
    expect(moveItem({ one: 'A' }, { item: 'A' }, 'two', false)).toEqual({ two: 'A' });
  });

  it('keeps a reusable item in every slot it was dropped on', () => {
    expect(moveItem({ one: 'A' }, { item: 'A' }, 'two', true)).toEqual({ one: 'A', two: 'A' });
  });

  it('swaps items when dragging between filled slots', () => {
    expect(moveItem({ one: 'A', two: 'B' }, { item: 'A', fromSlotId: 'one' }, 'two', false)).toEqual({ one: 'B', two: 'A' });
  });

  it('removes an item dragged back to the pool', () => {
    expect(moveItem({ one: 'A', two: 'B' }, { item: 'A', fromSlotId: 'one' }, null, false)).toEqual({ two: 'B' });
  });
});
