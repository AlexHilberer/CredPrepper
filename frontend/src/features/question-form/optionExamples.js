import { draftToQuestion, emptyDraft } from '../../domain/question/draftConvert.js';
import { hasStepLabels } from '../../domain/question/dragDrop.js';

/** Which part of the draft each type's examples fill in. */
const SLICES = {
  multiple_choice: 'choices',
  dropdown: 'dropdown',
  drag_drop: 'dragDrop',
  statements: 'statements',
  answer_reveal: 'answerText',
};

const choices = (...entries) => entries.map(([text, isCorrect = false]) => ({ text, isCorrect }));
const blank = (id, options, answerIndex, label = '') => ({ id, label, options, answerIndex });
const slot = (id, label, answerIndex) => ({ id, label, answerIndex });

/** One worked example for every option the answer forms offer, shown as an accordion next to the control. */
export const OPTION_EXAMPLES = {
  multiple_choice: [
    {
      id: 'single',
      title: 'One correct choice',
      hint: 'Tick one choice. The user picks a single answer.',
      stem: 'Which Azure service stores unstructured data such as images and backups?',
      slice: choices(['Azure Blob Storage', true], ['Azure SQL Database'], ['Azure Cosmos DB'], ['Azure Key Vault']),
    },
    {
      id: 'several',
      title: 'Several correct choices ("choose two")',
      hint: 'Tick every correct choice. The question then asks for that many answers.',
      stem: 'Which two Azure services can store files? Each correct answer presents a complete solution.',
      slice: choices(['Azure Blob Storage', true], ['Azure Files', true], ['Azure Key Vault'], ['Azure Monitor']),
    },
  ],
  dropdown: [
    {
      id: 'rows',
      title: 'One dropdown per row',
      hint: 'Choose "One per row", name each dropdown and list its options with the correct one marked.',
      stem: 'You plan to create a storage account. Select the correct option for each setting.',
      slice: {
        layout: 'rows',
        template: '',
        blanks: [
          blank('blank_1', ['LRS', 'GRS', 'ZRS'], 1, 'Redundancy for data in a second region'),
          blank('blank_2', ['Hot', 'Cool', 'Archive'], 1, 'Access tier for rarely used data'),
        ],
      },
    },
    {
      id: 'code',
      title: 'Dropdowns inside code',
      hint: 'Choose "Inside code", paste the code and put a placeholder where an answer goes. Each placeholder becomes a dropdown in the code block.',
      stem: 'You need to print the numbers in ascending order.\n\nHow should you complete the Python code?',
      slice: {
        layout: 'code',
        template: 'numbers = [3, 1, 2]\nordered = {{blank_1}}(numbers)\n{{blank_2}}(ordered)',
        blanks: [blank('blank_1', ['sorted', 'reversed', 'len'], 0), blank('blank_2', ['print', 'input', 'open'], 0)],
      },
    },
    {
      id: 'prose',
      title: 'Dropdowns inside text',
      hint: 'Choose "Inside text", write the sentence and put a placeholder where an answer goes.',
      stem: 'Complete the sentences.',
      slice: {
        layout: 'prose',
        template:
          'Data in the {{blank_1}} tier is the cheapest to store, and {{blank_2}} storage ' +
          'keeps three copies in one datacenter.',
        blanks: [
          blank('blank_1', ['Hot', 'Cool', 'Archive'], 2),
          blank('blank_2', ['locally redundant', 'geo-redundant'], 0),
        ],
      },
    },
  ],
  drag_drop: [
    {
      id: 'rows',
      title: 'One target per row',
      hint: 'Choose "One per row": every target has a label and a correct item.',
      stem: 'Match each Azure service to the kind of resource it provides.',
      slice: {
        layout: 'rows',
        template: '',
        reuse: false,
        items: ['Compute', 'Storage', 'Networking'],
        slots: [
          slot('target_1', 'Virtual Machines', 0),
          slot('target_2', 'Blob Storage', 1),
          slot('target_3', 'Virtual Network', 2),
        ],
      },
    },
    {
      id: 'reuse',
      title: 'Items used more than once',
      hint: 'Switch on "Items can be used more than once" when one item fits several targets.',
      stem: 'Select the redundancy option that each storage account needs.',
      slice: {
        layout: 'rows',
        template: '',
        reuse: true,
        items: ['LRS', 'ZRS', 'GRS'],
        slots: [
          slot('target_1', 'Account for test data', 0),
          slot('target_2', 'Account for logs', 0),
          slot('target_3', 'Account for production data', 2),
        ],
      },
    },
    {
      id: 'code',
      title: 'Targets inside code',
      hint: 'Choose "Inside code" and put a placeholder where an item is dropped.',
      stem: 'Which values should you use in the Azure CLI command?',
      slice: {
        layout: 'code',
        template: 'az storage account create --name demo --sku {{target_1}} --kind {{target_2}}',
        reuse: false,
        items: ['Standard_LRS', 'StorageV2', 'Premium_ZRS'],
        slots: [slot('target_1', '', 0), slot('target_2', '', 1)],
      },
    },
    {
      id: 'prose',
      title: 'Targets inside text',
      hint: 'Choose "Inside text" and put a placeholder where an item is dropped.',
      stem: 'Complete the statement.',
      slice: {
        layout: 'prose',
        template: 'A {{target_1}} stores blobs, and a {{target_2}} stores messages.',
        reuse: false,
        items: ['container', 'queue', 'table'],
        slots: [slot('target_1', '', 0), slot('target_2', '', 1)],
      },
    },
    {
      id: 'ordering',
      title: 'Put steps in order',
      hint: 'Name the targets "Step 1", "Step 2" and so on: the question is then shown as numbered steps.',
      stem: 'You need to create a virtual machine. Which three actions should you perform in sequence?',
      slice: {
        layout: 'rows',
        template: '',
        reuse: false,
        items: ['Connect to the VM', 'Create a resource group', 'Create the virtual machine', 'Delete the VM'],
        slots: [slot('target_1', 'Step 1', 1), slot('target_2', 'Step 2', 2), slot('target_3', 'Step 3', 0)],
      },
    },
  ],
  statements: [
    {
      id: 'yes_no',
      title: 'Yes / No statements',
      hint: 'Every statement is answered on its own with Yes or No.',
      stem: 'For each statement, select Yes if it is true. Otherwise, select No.',
      slice: [
        { text: 'Azure Blob Storage can store virtual machine backups.', answer: 'Yes' },
        { text: 'Azure Key Vault is a relational database.', answer: 'No' },
      ],
    },
  ],
  answer_reveal: [
    {
      id: 'text',
      title: 'Answer as text (and a picture)',
      hint: 'Describe the answer in words. Paste or drop a screenshot with the correct selection marked if it helps.',
      stem: 'Review the exhibit and describe where you would configure the setting.',
      slice: 'In the Azure portal, open the storage account and choose Networking.',
    },
  ],
};

const draftOf = (type, example) => ({ ...emptyDraft(), type, stem: example.stem, [SLICES[type]]: example.slice });

/** The example as a question card (answers visible), built like the editor's own preview. */
export const exampleCard = (type, example) => ({
  ...draftToQuestion(draftOf(type, example)),
  number: 'example',
  status: undefined,
});

/**
 * The draft fields "Use this example" sets: the answer part of the type, and the question text only
 * while it is still empty.
 */
export function exampleFields(draft, type, example) {
  return { stem: draft.stem.trim() ? draft.stem : example.stem, [SLICES[type]]: structuredClone(example.slice) };
}

export const exampleDraft = (type, example) => draftOf(type, example);

/**
 * The ids of the examples that belong to what the draft currently has chosen: the ticked choices, a
 * layout, "used more than once", targets named like steps.
 */
export function activeExampleIds(type, draft) {
  if (type === 'multiple_choice')
    return [draft.choices.filter(choice => choice.isCorrect).length > 1 ? 'several' : 'single'];
  if (type === 'dropdown') return [draft.dropdown.layout];
  if (type === 'drag_drop') {
    const { layout, reuse, slots } = draft.dragDrop;
    return [
      layout,
      ...(reuse ? ['reuse'] : []),
      ...(layout === 'rows' && !reuse && hasStepLabels(slots) ? ['ordering'] : []),
    ];
  }
  return OPTION_EXAMPLES[type].map(example => example.id);
}
