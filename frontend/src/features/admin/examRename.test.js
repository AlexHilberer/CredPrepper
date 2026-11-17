import { describe, expect, it } from 'vitest';
import { renameChanges } from './examRename.js';

const exam = { code: 'AZ-900', title: 'Azure Fundamentals' };

describe('renameChanges', () => {
  it('sends only the fields that changed, trimmed', () => {
    expect(renameChanges(exam, { code: ' AZ-901 ', title: 'Azure Fundamentals' })).toEqual({ code: 'AZ-901' });
    expect(renameChanges(exam, { code: 'AZ-900', title: 'Azure Basics ' })).toEqual({ title: 'Azure Basics' });
    expect(renameChanges(exam, { code: 'X', title: 'Y' })).toEqual({ code: 'X', title: 'Y' });
  });

  it('is null when nothing changes or a field is empty', () => {
    expect(renameChanges(exam, { code: 'AZ-900 ', title: 'Azure Fundamentals' })).toBeNull();
    expect(renameChanges(exam, { code: '', title: 'Azure Fundamentals' })).toBeNull();
    expect(renameChanges(exam, { code: 'AZ-900', title: '  ' })).toBeNull();
  });
});
