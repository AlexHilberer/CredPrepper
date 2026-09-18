export const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
export const COLUMNS = ['Yes', 'No'];
export const LAYOUTS = ['rows', 'code', 'prose'];

export function nextId(prefix, existing) {
  let number = existing.length + 1;
  while (existing.some(item => item.id === `${prefix}_${number}`)) number += 1;
  return `${prefix}_${number}`;
}

export function insertAt(text, position, snippet) {
  return text.slice(0, position) + snippet + text.slice(position);
}

export function replaceAt(list, index, value) {
  return list.map((item, position) => (position === index ? value : item));
}

export function removeAt(list, index) {
  return list.filter((_, position) => position !== index);
}

export function removePlaceholder(template, id) {
  return template.replaceAll(`{{${id}}}`, '');
}

export const newBlank = id => ({ id, label: '', options: ['', ''], answerIndex: null });
export const newSlot = id => ({ id, label: '', answerIndex: null });

export function emptyDraft() {
  return {
    type: 'multiple_choice',
    areaId: '',
    stem: '',
    explanation: '',
    answerText: '',
    panelMode: 'none',
    panelId: '',
    newPanel: { kind: 'case_study', title: '', markdown: '' },
    choices: [0, 1, 2, 3].map(() => ({ text: '', isCorrect: false })),
    dropdown: { layout: 'rows', template: '', blanks: [newBlank('blank_1')] },
    dragDrop: { layout: 'rows', template: '', items: ['', ''], slots: [newSlot('target_1')], reuse: false },
    statements: [{ text: '', answer: 'Yes' }],
    statementColumns: COLUMNS,
  };
}

function templateFields({ layout, template }) {
  return layout === 'rows' ? { template: '', templateMode: '' } : { template, templateMode: layout };
}

export function draftPayload(draft) {
  switch (draft.type) {
    case 'multiple_choice':
      return {
        choices: draft.choices.map(choice => ({ text: choice.text })),
        answers: draft.choices.flatMap((choice, index) => (choice.isCorrect ? [LETTERS[index]] : [])),
      };
    case 'dropdown':
      return {
        ...templateFields(draft.dropdown),
        blanks: draft.dropdown.blanks.map(({ id, label, options, answerIndex }) => ({ id, label, options, answer: options[answerIndex] ?? null })),
      };
    case 'drag_drop':
      return {
        ...templateFields(draft.dragDrop),
        items: draft.dragDrop.items,
        reuse: draft.dragDrop.reuse,
        slots: draft.dragDrop.slots.map(({ id, label, answerIndex }) => ({ id, label, answer: draft.dragDrop.items[answerIndex] ?? null })),
      };
    case 'statements':
      return { statements: draft.statements, columns: draft.statementColumns };
    default:
      return {};
  }
}

export function draftToSubmission(draft) {
  return {
    type: draft.type,
    area_id: Number(draft.areaId) || null,
    stem: draft.stem,
    explanation: draft.explanation,
    answer_text: draft.type === 'answer_reveal' ? draft.answerText : '',
    payload: draftPayload(draft),
    panel_id: draft.panelMode === 'existing' ? Number(draft.panelId) || null : null,
    new_panel: draft.panelMode === 'new' ? draft.newPanel : null,
  };
}

function layoutOf({ template, templateMode }) {
  return template ? (templateMode || 'prose') : 'rows';
}

function indexOrNull(list, value) {
  const index = list.indexOf(value);
  return index === -1 ? null : index;
}

/** Turn an API question back into editor state (the inverse of draftToSubmission). */
export function questionToDraft(question) {
  const { payload } = question;
  const draft = {
    ...emptyDraft(),
    type: question.type,
    areaId: question.area_id ? String(question.area_id) : '',
    stem: question.stem,
    explanation: question.explanation,
    answerText: question.answer_text,
    panelMode: question.panel ? 'existing' : 'none',
    panelId: question.panel ? String(question.panel.id) : '',
  };
  if (question.type === 'multiple_choice') {
    draft.choices = payload.choices.map(choice => ({ text: choice.text, isCorrect: payload.answers.includes(choice.label) }));
  }
  if (question.type === 'dropdown') {
    draft.dropdown = {
      layout: layoutOf(payload),
      template: payload.template,
      blanks: payload.blanks.map(({ id, label, options, answer }) => ({ id, label, options, answerIndex: indexOrNull(options, answer) })),
    };
  }
  if (question.type === 'drag_drop') {
    draft.dragDrop = {
      layout: layoutOf(payload),
      template: payload.template,
      items: payload.items,
      reuse: payload.reuse,
      slots: payload.slots.map(({ id, label, answer }) => ({ id, label, answerIndex: indexOrNull(payload.items, answer) })),
    };
  }
  if (question.type === 'statements') {
    draft.statements = payload.statements.map(({ text, answer }) => ({ text, answer }));
    draft.statementColumns = payload.columns.length ? payload.columns : COLUMNS;
  }
  return draft;
}

/** Build the same question shape the API returns, so QuestionCard can render a live preview. */
export function draftToQuestion(draft, exam) {
  const payload = { choices: [], answers: [], blanks: [], statements: [], columns: [], slots: [], items: [], template: '', templateMode: '', reuse: false, ...draftPayload(draft) };
  payload.choices = payload.choices.map((choice, index) => ({ label: LETTERS[index], text: choice.text }));
  payload.slots = payload.slots.map((slot, index) => ({ ...slot, group: '', index }));
  const existingPanel = exam?.panels.find(panel => String(panel.id) === String(draft.panelId));
  return {
    number: 'preview',
    type: draft.type,
    status: 'Unverified',
    area: exam?.areas.find(area => String(area.id) === String(draft.areaId))?.name ?? null,
    stem: draft.stem,
    explanation: draft.explanation,
    answer_text: draft.type === 'answer_reveal' ? draft.answerText : '',
    payload,
    flags: {},
    panel: draft.panelMode === 'new' ? { ...draft.newPanel, html: '' }
      : draft.panelMode === 'existing' && existingPanel ? { ...existingPanel, html: '', markdown: '' } : null,
  };
}

const isBlank = text => !text?.trim();

function validateTemplate(errors, { layout, template }, ids) {
  if (layout === 'rows') return;
  const used = [...template.matchAll(/\{\{([^}]+)\}\}/g)].map(match => match[1]);
  if (ids.some(id => !used.includes(id)) || used.some(id => !ids.includes(id)) || new Set(used).size !== used.length) {
    errors['payload.template'] = 'Every placeholder must match one entry below and appear once.';
  }
}

/** Quick client-side checks; field paths match the server's error keys. */
export function validateDraft(draft) {
  const errors = {};
  if (!draft.areaId) errors.area_id = 'Choose the area this question belongs to.';
  if (isBlank(draft.stem)) errors.stem = 'Write the question.';
  if (draft.panelMode === 'existing' && !draft.panelId) errors.panel_id = 'Choose a case study or scenario.';
  if (draft.panelMode === 'new') {
    if (isBlank(draft.newPanel.title)) errors['new_panel.title'] = 'Give it a title.';
    if (isBlank(draft.newPanel.markdown)) errors['new_panel.markdown'] = 'Write the case study or scenario.';
  }
  if (draft.type === 'multiple_choice') {
    draft.choices.forEach((choice, index) => { if (isBlank(choice.text)) errors[`payload.choices.${index}.text`] = 'Fill in or remove this choice.'; });
    if (!draft.choices.some(choice => choice.isCorrect)) errors['payload.answers'] = 'Tick at least one correct choice.';
  }
  if (draft.type === 'dropdown') {
    const { blanks, layout } = draft.dropdown;
    blanks.forEach((blank, index) => {
      const path = `payload.blanks.${index}`;
      if (layout === 'rows' && isBlank(blank.label)) errors[`${path}.label`] = 'Add a label.';
      if (blank.options.some(isBlank) || new Set(blank.options).size !== blank.options.length) errors[`${path}.options`] = 'Options must be filled in and distinct.';
      if (blank.answerIndex === null) errors[`${path}.answer`] = 'Mark the correct option.';
    });
    validateTemplate(errors, draft.dropdown, blanks.map(blank => blank.id));
  }
  if (draft.type === 'drag_drop') {
    const { items, slots, reuse, layout } = draft.dragDrop;
    if (items.some(isBlank) || new Set(items).size !== items.length) errors['payload.items'] = 'Items must be filled in and distinct.';
    slots.forEach((slot, index) => {
      if (layout === 'rows' && isBlank(slot.label)) errors[`payload.slots.${index}.label`] = 'Add a label.';
      if (slot.answerIndex === null) errors[`payload.slots.${index}.answer`] = 'Choose the correct item.';
    });
    const answers = slots.map(slot => slot.answerIndex).filter(answer => answer !== null);
    if (!reuse && new Set(answers).size !== answers.length) errors['payload.slots'] = 'An item is used twice; allow reuse or pick different items.';
    validateTemplate(errors, draft.dragDrop, slots.map(slot => slot.id));
  }
  if (draft.type === 'statements') {
    draft.statements.forEach((statement, index) => { if (isBlank(statement.text)) errors[`payload.statements.${index}.text`] = 'Write the statement.'; });
  }
  if (draft.type === 'answer_reveal' && isBlank(draft.answerText)) errors.answer_text = 'Describe or show the answer.';
  return errors;
}
