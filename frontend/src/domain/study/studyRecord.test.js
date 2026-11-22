import { describe, expect, it } from 'vitest';
import { allTags, EMPTY_STUDY, isMarked, tagsOf, withResult, withTags } from './studyRecord.js';

const study = { ...EMPTY_STUDY, tags: { Net: [1, 2], vm: [2] }, marked: [2], boxes: { 1: 2 } };

describe('reading', () => {
  it("lists a question's tags sorted, its mark and all tags", () => {
    expect(tagsOf(study, 2)).toEqual(['Net', 'vm']);
    expect(tagsOf(study, 9)).toEqual([]);
    expect(isMarked(study, 2)).toBe(true);
    expect(isMarked(study, 1)).toBe(false);
    expect(allTags(study)).toEqual(['Net', 'vm']);
  });
});

describe('withTags', () => {
  it('replaces the tags of one question, keeps the spelling of an existing tag and drops empty tags', () => {
    const next = withTags(study, 2, ['net', 'new'], undefined);
    expect(next.tags).toEqual({ Net: [1, 2], new: [2] });
    expect(next.marked).toEqual([2]);
    expect(study.tags.vm).toEqual([2]);
  });

  it('sets and clears the difficult mark only when told', () => {
    expect(withTags(study, 1, ['Net'], true).marked).toEqual([1, 2]);
    expect(withTags(study, 2, ['Net', 'vm'], false).marked).toEqual([]);
    expect(withTags(study, 2, ['Net', 'vm']).marked).toEqual([2]);
  });
});

describe('withResult', () => {
  it('moves the box like the server and leaves the record alone when progress is not kept', () => {
    expect(withResult(study, 1, { correct: 1, total: 1 }).boxes).toEqual({ 1: 3 });
    expect(withResult(study, 5, { correct: 0, total: 1 }).boxes).toEqual({ 1: 2, 5: 1 });
    expect(withResult({ ...study, enabled: false }, 1, { correct: 1, total: 1 })).toEqual({ ...study, enabled: false });
  });

  it('starts from the earlier box when a result is corrected', () => {
    expect(withResult(study, 1, { correct: 0, total: 1 }, 2).boxes).toEqual({ 1: 1 });
  });
});
