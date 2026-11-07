import { problemList } from '../question-form/editorProblems.js';

/** Scrolls a form control into view and focuses it; false when it is not on the page. */
export function focusField(id) {
  const field = document.getElementById(id);
  if (!field) return false;
  field.scrollIntoView({ behavior: 'smooth', block: 'center' });
  field.focus({ preventScroll: true });
  return true;
}

/** Waits for the errors to render, then focuses the first field that has one. */
export function focusFirstProblem(errors) {
  const first = problemList(errors).find(problem => problem.id);
  if (first) requestAnimationFrame(() => focusField(first.id));
}
