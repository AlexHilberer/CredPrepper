import { describe, expect, it } from 'vitest';
import { emptyDraft } from '../../domain/question/draftConvert.js';
import { validateDraft } from './draftValidate.js';
import { activeExampleIds, exampleCard, exampleDraft, exampleFields, OPTION_EXAMPLES } from './optionExamples.js';
import { TYPE_LABELS } from '../../domain/question/questionTypes.js';

const everyExample = Object.entries(OPTION_EXAMPLES).flatMap(([type, examples]) =>
  examples.map(example => [type, example]),
);

describe('OPTION_EXAMPLES', () => {
  it('has at least one example for every question type and unique ids within a type', () => {
    expect(Object.keys(OPTION_EXAMPLES).sort()).toEqual(Object.keys(TYPE_LABELS).sort());
    for (const [type, examples] of Object.entries(OPTION_EXAMPLES))
      expect(new Set(examples.map(example => example.id)).size, type).toBe(examples.length);
  });

  it('covers every layout and option the answer forms offer', () => {
    const ids = type => OPTION_EXAMPLES[type].map(example => example.id);
    expect(ids('multiple_choice')).toEqual(['single', 'several']);
    expect(ids('dropdown')).toEqual(['rows', 'code', 'prose']);
    expect(ids('drag_drop')).toEqual(['rows', 'reuse', 'code', 'prose', 'ordering']);
  });

  it.each(everyExample)('%s example "%s" is a valid, answerable question', (type, example) => {
    expect(validateDraft({ ...exampleDraft(type, example), areaId: '1' })).toEqual({});
    const card = exampleCard(type, example);
    expect(card.type).toBe(type);
    expect(card.stem.length).toBeGreaterThan(10);
  });

  it('shows the layout, reuse and ordering each example is about', () => {
    const card = id =>
      exampleCard(
        'drag_drop',
        OPTION_EXAMPLES.drag_drop.find(example => example.id === id),
      );
    expect(card('reuse').payload.reuse).toBe(true);
    expect(card('code').payload.templateMode).toBe('code');
    expect(card('prose').payload.templateMode).toBe('prose');
    expect(card('ordering').payload.slots.map(slot => slot.label)).toEqual(['Step 1', 'Step 2', 'Step 3']);
    expect(exampleCard('multiple_choice', OPTION_EXAMPLES.multiple_choice[1]).payload.answers).toEqual(['A', 'B']);
  });
});

describe('exampleFields', () => {
  const example = OPTION_EXAMPLES.dropdown[1];

  it('sets the answer part and fills the question text only while it is empty', () => {
    const fields = exampleFields({ ...emptyDraft(), type: 'dropdown' }, 'dropdown', example);
    expect(fields.dropdown.layout).toBe('code');
    expect(fields.stem).toBe(example.stem);
    expect(exampleFields({ ...emptyDraft(), stem: 'My own question' }, 'dropdown', example).stem).toBe(
      'My own question',
    );
  });

  it('hands out a copy, so editing the draft never changes the example', () => {
    const fields = exampleFields(emptyDraft(), 'dropdown', example);
    fields.dropdown.blanks[0].options.push('x');
    expect(example.slice.blanks[0].options).toHaveLength(3);
  });
});

describe('activeExampleIds', () => {
  const draft = (changes = {}) => ({ ...emptyDraft(), ...changes });
  const withDragDrop = changes => draft({ dragDrop: { ...emptyDraft().dragDrop, ...changes } });

  it('follows the ticked choices', () => {
    const ticked = count => draft({ choices: [0, 1, 2, 3].map(index => ({ text: '', isCorrect: index < count })) });
    expect([0, 1, 2].map(count => activeExampleIds('multiple_choice', ticked(count)))).toEqual([
      ['single'],
      ['single'],
      ['several'],
    ]);
  });

  it('shows the example of the layout that is chosen, for dropdowns', () => {
    for (const layout of ['rows', 'code', 'prose'])
      expect(activeExampleIds('dropdown', draft({ dropdown: { ...emptyDraft().dropdown, layout } }))).toEqual([layout]);
  });

  it('shows the layout example, and reuse and ordering only when they are in use', () => {
    expect(activeExampleIds('drag_drop', withDragDrop({ layout: 'code' }))).toEqual(['code']);
    expect(activeExampleIds('drag_drop', withDragDrop({ reuse: true }))).toEqual(['rows', 'reuse']);
    const steps = [
      { id: 'a', label: 'Step 1', answerIndex: null },
      { id: 'b', label: 'Step 2', answerIndex: null },
    ];
    expect(activeExampleIds('drag_drop', withDragDrop({ slots: steps }))).toEqual(['rows', 'ordering']);
    expect(activeExampleIds('drag_drop', withDragDrop({ slots: steps, reuse: true }))).toEqual(['rows', 'reuse']);
    expect(activeExampleIds('drag_drop', withDragDrop({ layout: 'prose', slots: steps }))).toEqual(['prose']);
  });

  it('keeps the single example of statements and Custom questions', () => {
    expect(activeExampleIds('statements', draft())).toEqual(['yes_no']);
    expect(activeExampleIds('answer_reveal', draft())).toEqual(['text']);
  });
});
