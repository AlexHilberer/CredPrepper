/** A worked example of a dropdown question with answers inside a code block, offered in the editor. */
export const PYTHON_DROPDOWN_EXAMPLE = {
  stem: 'You need to print the numbers in ascending order.\n\nHow should you complete the Python code?',
  template: 'numbers = [3, 1, 2]\nordered = {{blank_1}}(numbers)\n{{blank_2}}(ordered)',
  blanks: [
    { id: 'blank_1', label: '', options: ['sorted', 'reversed', 'len'], answerIndex: 0 },
    { id: 'blank_2', label: '', options: ['print', 'input', 'open'], answerIndex: 0 },
  ],
};

/** The draft after "Use this example"; the question text is only replaced while it is still empty. */
export function applyPythonExample(draft) {
  const { stem, template, blanks } = PYTHON_DROPDOWN_EXAMPLE;
  return {
    stem: draft.stem.trim() ? draft.stem : stem,
    dropdown: { ...draft.dropdown, layout: 'code', template, blanks: blanks.map(blank => ({ ...blank, options: [...blank.options] })) },
  };
}
