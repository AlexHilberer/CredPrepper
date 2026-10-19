import { draftToQuestion, emptyDraft } from './questionDraft.js';
import { PYTHON_DROPDOWN_EXAMPLE } from './questionExamples.js';

const EXAMPLE_DRAFTS = {
  multiple_choice: {
    stem: 'Which Azure service stores unstructured data such as images and backups?',
    choices: ['Azure Blob Storage', 'Azure SQL Database', 'Azure Cosmos DB', 'Azure Key Vault'].map((text, index) => ({ text, isCorrect: index === 0 })),
    explanation: 'Blob Storage is built for large amounts of unstructured data. Tick several choices for "choose two" questions.',
  },
  dropdown: {
    stem: PYTHON_DROPDOWN_EXAMPLE.stem,
    dropdown: { layout: 'code', template: PYTHON_DROPDOWN_EXAMPLE.template, blanks: PYTHON_DROPDOWN_EXAMPLE.blanks },
    explanation: 'sorted() returns a new ascending list and print() shows it. Each gap in the code is a dropdown with one correct option.',
  },
  drag_drop: {
    stem: 'Match each Azure service to the kind of resource it provides.',
    dragDrop: {
      layout: 'rows',
      template: '',
      items: ['Compute', 'Storage', 'Networking'],
      slots: [{ id: 'target_1', label: 'Virtual Machines', answerIndex: 0 }, { id: 'target_2', label: 'Blob Storage', answerIndex: 1 }, { id: 'target_3', label: 'Virtual Network', answerIndex: 2 }],
      reuse: false,
    },
    explanation: 'Users drag each item onto its target. Switch on "reuse" when one item can fit several targets.',
  },
  statements: {
    stem: 'For each statement, select Yes if it is true. Otherwise, select No.',
    statements: [{ text: 'Azure Blob Storage can store virtual machine backups.', answer: 'Yes' }, { text: 'Azure Key Vault is a relational database.', answer: 'No' }],
    explanation: 'Every statement is answered on its own with Yes or No.',
  },
  answer_reveal: {
    stem: 'Review the exhibit and describe where you would configure the setting.',
    answerText: 'In the Azure portal, open the storage account and choose Networking.',
    explanation: 'Hotspot questions are not graded: users reveal the answer and judge themselves. Prefer another type when you can.',
  },
};

export const exampleDraft = type => ({ ...emptyDraft(), ...EXAMPLE_DRAFTS[type], type });

/** A finished example question for a type, in the shape the question card renders (built like the editor's own preview). */
export function exampleQuestion(type) {
  return { ...draftToQuestion(exampleDraft(type)), number: 'example', status: undefined };
}
