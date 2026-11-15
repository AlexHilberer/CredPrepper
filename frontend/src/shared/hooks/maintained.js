/** The exams a person may maintain (every exam for an admin), narrowed by an optional predicate. */
export function maintainedExams(exams, user, filter) {
  const mine = exams.filter(exam => user.is_admin || user.maintained_exams?.includes(exam.slug));
  return filter ? mine.filter(filter) : mine;
}
