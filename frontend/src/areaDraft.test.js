import { describe, expect, it } from 'vitest';
import { addRow, isChanged, moveRow, problemWith, questionsLeftWithoutArea, rowsFrom, toBody } from './areaDraft.js';

const saved = [{ id: 1, name: 'Compute', count: 4 }, { id: 2, name: 'Network', count: 3 }];

describe('area editor rows', () => {
  it('starts unchanged and sends known ids with the names', () => {
    const rows = rowsFrom(saved);
    expect(isChanged(saved, rows)).toBe(false);
    expect(toBody(rows)).toEqual({ areas: [{ id: 1, name: 'Compute' }, { id: 2, name: 'Network' }] });
  });

  it('notices renames, moves, additions and removals', () => {
    const rows = rowsFrom(saved);
    expect(isChanged(saved, rows.map(row => (row.id === 1 ? { ...row, name: 'Compute ' } : row)))).toBe(false);
    expect(isChanged(saved, rows.map(row => (row.id === 1 ? { ...row, name: 'VMs' } : row)))).toBe(true);
    expect(isChanged(saved, moveRow(rows, 0, 1))).toBe(true);
    expect(isChanged(saved, addRow(rows, 1))).toBe(true);
    expect(isChanged(saved, rows.slice(1))).toBe(true);
  });

  it('sends new areas without an id', () => {
    const rows = addRow(rowsFrom(saved), 1).map(row => ({ ...row, name: row.id === null ? ' Security ' : row.name }));
    expect(toBody(rows).areas.at(-1)).toEqual({ name: 'Security' });
  });

  it('keeps rows in place at the edges', () => {
    const rows = rowsFrom(saved);
    expect(moveRow(rows, 0, -1)).toBe(rows);
    expect(moveRow(rows, 1, 1)).toBe(rows);
  });
});

describe('problemWith', () => {
  it('accepts good names and reports the first problem otherwise', () => {
    expect(problemWith(rowsFrom(saved))).toBeNull();
    expect(problemWith([])).toMatch('at least one');
    expect(problemWith(rowsFrom(saved).map(row => ({ ...row, name: ' ' })))).toMatch('needs a name');
    expect(problemWith(rowsFrom(saved).map(row => ({ ...row, name: 'Same' })))).toMatch('different');
    expect(problemWith(rowsFrom(saved).map((row, index) => ({ ...row, name: index ? 'compute' : 'Compute' })))).toMatch('different');
  });
});

describe('questionsLeftWithoutArea', () => {
  it('adds up the questions of the removed areas', () => {
    expect(questionsLeftWithoutArea(saved, rowsFrom(saved))).toBe(0);
    expect(questionsLeftWithoutArea(saved, rowsFrom(saved).slice(1))).toBe(4);
    expect(questionsLeftWithoutArea(saved, [])).toBe(7);
  });
});
