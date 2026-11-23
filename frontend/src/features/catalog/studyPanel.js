import { queryOfSelection } from '../../domain/study/filterGroups.js';

/** The route of each study mode below the exam page. */
export const MODE_PATHS = { practice: 'questions', cards: 'cards', exam: 'exam' };

/** A mode's address, optionally with the filter it starts with in the query. */
export const modeUrl = (examUrl, mode, selection = {}) => {
  const query = queryOfSelection(selection);
  return `${examUrl}/${MODE_PATHS[mode]}${query ? `?${query}` : ''}`;
};
