/** The texts behind the "?" tips of Exam maintenance. */
export const REVIEW_HELP = {
  questions:
    'Every question of the exams you maintain, in one list. A question is verified when a maintainer has read it ' +
    'and stands behind it, and learners can tell the difference.',
  actions:
    'Verify marks a question as checked by you. Retire hides it from practice but keeps it, so it can come back. ' +
    'Delete moves it to the trash, where an admin can restore it; only "Delete for good" there cannot be undone.',
  noArea: "The question is not assigned to one of the exam's areas, so area filters and scores skip it.",
  revealOnly:
    'Reveal only is a question type where the learner thinks, clicks to reveal the solution and grades themselves; ' +
    'it has no choices or blanks, so the app cannot grade it. It often means a question lost its answer options in an ' +
    'import: turn it into a choice, dropdown or matching question, or accept it if it is meant to be reveal-only.',
  changedByVerifier:
    'The verifier proposed a correction, so the question went back to Unverified. The earlier version is kept: ' +
    'compare it, accept the new one with Verify, or restore the earlier one.',
  verifier:
    'The verifier compares questions with the documentation. Only admins start checks, because each one uses model time.',
  filters:
    'Narrow the list by area, question type or check result. Within one filter any ticked value matches; ' +
    'different filters must all match.',
  selectCap: 'Selecting is capped at 300 questions, so one run cannot queue an unbounded amount of model work.',
  search:
    'Searching every exam means reading all their questions, so it needs at least 3 characters and starts on Enter. ' +
    'Pick one exam to search as you type.',
  flags:
    'A flag is a learner telling you a question is wrong or should be retired. Maintainers of the exam answer it; ' +
    'the learner sees your decision.',
  cases:
    'Several questions can share one case study or scenario text, so you correct it once for all of them. ' +
    'Exam mode keeps those questions together.',
  areasFor: isAdmin =>
    'An area is a topic of the exam; progress and exam scores are reported per area. ' +
    (isAdmin
      ? 'Removing an area leaves its questions without an area, so they drop out of area scores until you reassign them.'
      : 'Only admins can remove an area; its questions would be left without one.'),
};
