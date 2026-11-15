/**
 * Saves an edit and optionally verifies it. `known.version` moves to the version the save returned, so a
 * retry after a failed verify does not send the old one and get refused.
 */
export async function saveEdit(client, questionId, submission, known, andVerify) {
  const question = await client.updateQuestion(questionId, submission, known.version);
  known.version = question.version;
  if (andVerify) await client.verifyQuestion(questionId, question.version);
  return question;
}
