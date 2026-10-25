import { describe, expect, it } from 'vitest';
import { emptyDraft } from './draftConvert.js';
import { validateDraft } from './draftValidate.js';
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
