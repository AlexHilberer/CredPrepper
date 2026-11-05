const sortedExams = exams => [...(exams ?? [])].sort().join();

/** Whether the role or maintained exams differ from the saved user, ignoring the order of the exams. */
export const isUserChanged = (user, draft) =>
  draft.role !== user.role || sortedExams(draft.maintained_exams) !== sortedExams(user.maintained_exams);
