/**
 * Saves an edit (a maintainer's edit verifies the question) and optionally sets it back to unverified.
 * `known.version` moves to the version the save returned, so a retry after a failed second step does not
 * send the old one and get refused.
 */
export async function saveEdit(client, questionId, submission, known, andUnverify) {
  const question = await client.updateQuestion(questionId, submission, known.version);
  known.version = question.version;
  if (andUnverify) await client.unverifyQuestion(questionId, question.version);
  return question;
}
