export const TYPE_LABELS = {
  multiple_choice: 'Multiple choice',
  dropdown: 'Dropdown',
  drag_drop: 'Drag & drop',
  statements: 'Yes / No',
  answer_reveal: 'Hotspot',
};

export const CONTEXT_LABELS = { case_study: 'Case studies', scenario: 'Scenarios', none: 'Standalone questions' };

export const TYPE_DETAILS = {
  multiple_choice: { symbol: '◉', description: 'Pick one or more correct answers from a list.' },
  dropdown: { symbol: '▾', description: 'Choose the right option in each gap, e.g. inside a command.' },
  drag_drop: { symbol: '⇄', description: 'Drag items onto the targets they belong to.' },
  statements: { symbol: 'Y/N', description: 'Answer each statement with yes or no.' },
  answer_reveal: { symbol: '◎', description: 'Show an exhibit; the answer is revealed as text or an image.' },
};
