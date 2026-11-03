const POSITIONAL = /\b(all|none|both|neither)\b.{0,12}\b(above|these|them)\b|\b(a|b|c|d|e)\s+(and|or)\s+(a|b|c|d|e)\b/i;

function hash(text) {
  let value = 2166136261;
  for (const char of text) value = Math.imul(value ^ char.charCodeAt(0), 16777619);
  return value >>> 0;
}

function randomGenerator(seed) {
  let state = hash(String(seed)) || 1;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

export function shuffled(items, random) {
  const copy = [...items];
  for (let index = copy.length - 1; index > 0; index -= 1) {
    const other = Math.floor(random() * (index + 1));
    [copy[index], copy[other]] = [copy[other], copy[index]];
  }
  return copy;
}

function shuffleChoices(payload, random) {
  if (payload.choices.some(choice => POSITIONAL.test(choice.text))) return payload;
  const order = shuffled(payload.choices, random);
  const relabelled = new Map(order.map((choice, index) => [choice.label, String.fromCharCode(65 + index)]));
  return {
    ...payload,
    choices: order.map(choice => ({ ...choice, label: relabelled.get(choice.label) })),
    answers: payload.answers.map(label => relabelled.get(label)),
  };
}

/** The question with its answer options in a random but repeatable order (by seed and question), where order carries no meaning. */
export function shuffleQuestion(question, seed) {
  const random = randomGenerator(`${seed}:${question.id}`);
  const payload = question.payload;
  if (question.type === 'multiple_choice') return { ...question, payload: shuffleChoices(payload, random) };
  if (question.type === 'dropdown') return { ...question, payload: { ...payload, blanks: payload.blanks.map(blank => ({ ...blank, options: shuffled(blank.options, random) })) } };
  if (question.type === 'drag_drop') return { ...question, payload: { ...payload, items: shuffled(payload.items, random) } };
  if (question.type === 'statements') return { ...question, payload: { ...payload, statements: shuffled(payload.statements, random) } };
  return question;
}
