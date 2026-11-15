import { isOrdering } from './dragDrop.js';

export const TYPE_LABELS = {
  multiple_choice: 'Multiple choice',
  dropdown: 'Dropdown',
  drag_drop: 'Drag & drop',
  statements: 'Yes / No',
  answer_reveal: 'Custom',
};

/** The label of a question's type; an ordering is shown as such although it is stored as a drag and drop. */
export const typeLabel = question =>
  question.type === 'drag_drop' && isOrdering(question.payload) ? 'Ordering' : TYPE_LABELS[question.type];

export const PANEL_KIND_LABELS = { case_study: 'Case study', scenario: 'Scenario' };

export const CONTEXT_LABELS = { case_study: 'Case studies', scenario: 'Scenarios', none: 'Standalone questions' };

export const TYPE_DETAILS = {
  multiple_choice: { symbol: '◉', description: 'Pick one or more correct answers from a list.' },
  dropdown: { symbol: '▾', description: 'Choose the right option in each gap, e.g. inside a command.' },
  drag_drop: { symbol: '⇄', description: 'Drag items onto the targets they belong to.' },
  statements: { symbol: 'Y/N', description: 'Answer each statement with yes or no.' },
  answer_reveal: {
    symbol: '◎',
    description: 'Anything the other types cannot hold: show an exhibit, the answer is revealed as text or an image.',
  },
};
