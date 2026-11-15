import { describe, expect, it } from 'vitest';
import { insertAt, move, nextId, removePlaceholder, shiftAnswer, toggleItem } from './listOps.js';

describe('list helpers', () => {
  it('picks the next free id', () => {
    expect(nextId('blank', [{ id: 'blank_1' }, { id: 'blank_2' }])).toBe('blank_3');
    expect(nextId('blank', [{ id: 'blank_2' }])).toBe('blank_3');
  });

  it('inserts and removes placeholders', () => {
    expect(insertAt('az  --name', 3, '{{verb}}')).toBe('az {{verb}} --name');
    expect(removePlaceholder('az {{verb}} x', 'verb')).toBe('az  x');
  });

  it('moves an item and stays put at the ends', () => {
    expect(move(['a', 'b', 'c'], 0, 1)).toEqual(['b', 'a', 'c']);
    expect(move(['a', 'b', 'c'], 2, -1)).toEqual(['a', 'c', 'b']);
    const list = ['a', 'b'];
    expect(move(list, 0, -1)).toBe(list);
    expect(move(list, 1, 1)).toBe(list);
  });
});

describe('toggleItem', () => {
  it('adds a missing value and removes a present one without changing the original', () => {
    const list = ['a', 'b'];
    expect(toggleItem(list, 'c')).toEqual(['a', 'b', 'c']);
    expect(toggleItem(list, 'a')).toEqual(['b']);
    expect(list).toEqual(['a', 'b']);
  });
});

describe('shiftAnswer', () => {
  it('clears the answer that was removed and moves the later ones up', () => {
    expect(shiftAnswer(1, 1)).toBeNull();
    expect(shiftAnswer(3, 1)).toBe(2);
    expect(shiftAnswer(0, 1)).toBe(0);
    expect(shiftAnswer(null, 1)).toBeNull();
  });
});
