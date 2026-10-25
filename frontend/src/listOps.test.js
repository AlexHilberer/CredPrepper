import { describe, expect, it } from 'vitest';
import { insertAt, move, nextId, removePlaceholder } from './listOps.js';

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
