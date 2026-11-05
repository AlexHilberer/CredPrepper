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
    draft.choices.forEach((choice, index) => {
      if (isBlank(choice.text)) errors[`payload.choices.${index}.text`] = 'Fill in or remove this choice.';
    });
    if (!draft.choices.some(choice => choice.isCorrect))
      errors['payload.answers'] = 'Tick at least one correct choice.';
  }
  if (draft.type === 'dropdown') {
    const { blanks, layout } = draft.dropdown;
    blanks.forEach((blank, index) => {
      const path = `payload.blanks.${index}`;
      if (layout === 'rows' && isBlank(blank.label)) errors[`${path}.label`] = 'Add a label.';
      if (blank.options.some(isBlank) || new Set(blank.options).size !== blank.options.length)
        errors[`${path}.options`] = 'Options must be filled in and distinct.';
      if (blank.answerIndex === null) errors[`${path}.answer`] = 'Mark the correct option.';
    });
    validateTemplate(
      errors,
      draft.dropdown,
      blanks.map(blank => blank.id),
    );
  }
  if (draft.type === 'drag_drop') {
    const { items, slots, reuse, layout } = draft.dragDrop;
    if (items.some(isBlank) || new Set(items).size !== items.length)
      errors['payload.items'] = 'Items must be filled in and distinct.';
    slots.forEach((slot, index) => {
      if (layout === 'rows' && isBlank(slot.label)) errors[`payload.slots.${index}.label`] = 'Add a label.';
      if (slot.answerIndex === null) errors[`payload.slots.${index}.answer`] = 'Choose the correct item.';
    });
    const answers = slots.map(slot => slot.answerIndex).filter(answer => answer !== null);
    if (!reuse && new Set(answers).size !== answers.length)
      errors['payload.slots'] = 'An item is used twice; allow reuse or pick different items.';
    validateTemplate(
      errors,
      draft.dragDrop,
      slots.map(slot => slot.id),
    );
  }
  if (draft.type === 'statements') {
    draft.statements.forEach((statement, index) => {
      if (isBlank(statement.text)) errors[`payload.statements.${index}.text`] = 'Write the statement.';
    });
  }
  if (draft.type === 'answer_reveal' && isBlank(draft.answerText)) errors.answer_text = 'Describe or show the answer.';
  return errors;
}
