function countMatches(expected, response) {
  const correct = expected.filter(([key, answer]) => response[key] === answer).length;
  return { correct, total: expected.length };
}

export function expectedAnswers(question) {
  const { payload } = question;
  switch (question.type) {
    case 'dropdown':
      return payload.blanks.map(blank => [blank.id, blank.answer]);
    case 'drag_drop':
      return payload.slots.map(slot => [slot.id, slot.answer]);
    case 'statements':
      return payload.statements.map((statement, index) => [index, statement.answer]);
    default:
      return [];
  }
}

export function emptyResponse(question) {
  return question.type === 'multiple_choice' ? [] : {};
}

export function isAnswered(question, response) {
  if (question.type === 'answer_reveal') return true;
  if (question.type === 'multiple_choice') return response.length > 0;
  return Object.values(response).some(Boolean);
}

export function gradeQuestion(question, response) {
  if (question.type === 'answer_reveal') return null;
  if (question.type === 'multiple_choice') {
    const { answers } = question.payload;
    const isCorrect = response.length === answers.length && response.every(label => answers.includes(label));
    return { correct: Number(isCorrect), total: 1 };
  }
  return countMatches(expectedAnswers(question), response);
}
