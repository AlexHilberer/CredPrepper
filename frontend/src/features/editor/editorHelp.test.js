import { describe, expect, it } from 'vitest';
import { EDITOR_HELP } from './editorHelp.js';
import { TYPE_LABELS } from '../../domain/question/questionTypes.js';

describe('EDITOR_HELP', () => {
  it('explains every section and every answer type', () => {
    for (const key of ['question', 'explanation', 'panel']) expect(EDITOR_HELP[key].length, key).toBeGreaterThan(40);
    expect(Object.keys(EDITOR_HELP.answers).sort()).toEqual(Object.keys(TYPE_LABELS).sort());
  });
});
