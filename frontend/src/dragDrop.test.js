import { describe, expect, it } from 'vitest';
import { hasStepLabels, isOrdering, moveItem, tapAction } from './dragDrop.js';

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
    expect(moveItem({ one: 'A', two: 'B' }, { item: 'A', fromSlotId: 'one' }, 'two', false)).toEqual({
      one: 'B',
      two: 'A',
    });
  });

  it('removes an item dragged back to the pool', () => {
    expect(moveItem({ one: 'A', two: 'B' }, { item: 'A', fromSlotId: 'one' }, null, false)).toEqual({ two: 'B' });
  });
});

describe('tapAction', () => {
  const pool = item => ({ kind: 'item', item });
  const placed = (item, fromSlotId) => ({ kind: 'item', item, fromSlotId });

  it('picks an item up and puts it into a target on the next tap', () => {
    const picked = tapAction({}, null, pool('A'), false);
    expect(picked).toEqual({ response: {}, selection: { item: 'A', fromSlotId: null } });
    expect(tapAction({}, picked.selection, { kind: 'slot', slotId: 'one' }, false)).toEqual({
      response: { one: 'A' },
      selection: null,
    });
  });

  it('tapping the picked item again puts it back', () => {
    const selection = { item: 'A', fromSlotId: null };
    expect(tapAction({}, selection, pool('A'), false).selection).toBeNull();
  });

  it('switches the choice when another pool item is tapped', () => {
    expect(tapAction({}, { item: 'A', fromSlotId: null }, pool('B'), false).selection).toEqual({
      item: 'B',
      fromSlotId: null,
    });
  });

  it('picks up a placed item from its target and returns it to the pool when the pool is tapped', () => {
    const picked = tapAction({ one: 'A' }, null, { kind: 'slot', slotId: 'one' }, false);
    expect(picked.selection).toEqual({ item: 'A', fromSlotId: 'one' });
    expect(tapAction({ one: 'A' }, picked.selection, { kind: 'pool' }, false)).toEqual({
      response: {},
      selection: null,
    });
  });

  it('swaps with a placed item when another item is picked and a filled target is tapped', () => {
    const response = { one: 'A', two: 'B' };
    expect(
      tapAction(response, { item: 'A', fromSlotId: 'one' }, { kind: 'slot', slotId: 'two' }, false).response,
    ).toEqual({ one: 'B', two: 'A' });
    expect(tapAction(response, { item: 'A', fromSlotId: 'one' }, placed('B', 'two'), false).response).toEqual({
      one: 'B',
      two: 'A',
    });
  });

  it('replaces the item of a filled target with a pool item', () => {
    expect(
      tapAction({ one: 'B' }, { item: 'A', fromSlotId: null }, { kind: 'slot', slotId: 'one' }, false).response,
    ).toEqual({ one: 'A' });
  });

  it('keeps a reusable item in every target it was put into', () => {
    expect(
      tapAction({ one: 'A' }, { item: 'A', fromSlotId: null }, { kind: 'slot', slotId: 'two' }, true).response,
    ).toEqual({ one: 'A', two: 'A' });
  });

  it('ignores a tap on an empty target or the pool when nothing is picked', () => {
    expect(tapAction({}, null, { kind: 'slot', slotId: 'one' }, false)).toEqual({ response: {}, selection: null });
    expect(tapAction({}, null, { kind: 'pool' }, false)).toEqual({ response: {}, selection: null });
  });

  it('tapping the target the item came from just drops the selection', () => {
    expect(tapAction({ one: 'A' }, { item: 'A', fromSlotId: 'one' }, { kind: 'slot', slotId: 'one' }, false)).toEqual({
      response: { one: 'A' },
      selection: null,
    });
  });
});

describe('isOrdering', () => {
  const steps = [
    { label: 'Step 1:', answer: 'a' },
    { label: 'Step 2:', answer: 'b' },
  ];
  it('is true for step targets used once', () => {
    expect(isOrdering({ slots: steps, template: '', reuse: false })).toBe(true);
    expect(
      isOrdering({
        slots: [
          { label: '1', answer: 'a' },
          { label: '2.', answer: 'b' },
        ],
      }),
    ).toBe(true);
  });
  it('is false for named targets, reuse, a template, repeated answers or no targets', () => {
    expect(isOrdering({ slots: [{ label: 'Pull request', answer: 'a' }] })).toBe(false);
    expect(isOrdering({ slots: steps, reuse: true })).toBe(false);
    expect(isOrdering({ slots: steps, template: 'x {{1}}' })).toBe(false);
    expect(
      isOrdering({
        slots: [
          { label: 'Step 1', answer: 'a' },
          { label: 'Step 2', answer: 'a' },
        ],
      }),
    ).toBe(false);
    expect(isOrdering({ slots: [] })).toBe(false);
    expect(isOrdering(undefined)).toBe(false);
  });
});

describe('hasStepLabels', () => {
  it('is true only when every target is named like a position', () => {
    expect(hasStepLabels([{ label: 'Step 1' }, { label: '2' }, { label: ' step 3: ' }])).toBe(true);
    expect(hasStepLabels([{ label: 'Step 1' }, { label: 'Virtual Machines' }])).toBe(false);
    expect(hasStepLabels([])).toBe(false);
    expect(hasStepLabels([{ id: 'x' }])).toBe(false);
  });
});
