import { describe, expect, it } from 'vitest';
import { emptyDraft, validateDraft } from './questionDraft.js';
import { applyPythonExample } from './questionExamples.js';

describe('applyPythonExample', () => {
  it('fills a valid code dropdown, so users see a working question', () => {
    const draft = emptyDraft();
    const patch = applyPythonExample({ ...draft, type: 'dropdown' });
    const errors = validateDraft({ ...draft, type: 'dropdown', areaId: '1', ...patch });
    expect(errors).toEqual({});
    expect(patch.dropdown.layout).toBe('code');
  });

  it('keeps a question text the user already wrote', () => {
    const patch = applyPythonExample({ ...emptyDraft(), stem: 'My own question' });
    expect(patch.stem).toBe('My own question');
  });
});
