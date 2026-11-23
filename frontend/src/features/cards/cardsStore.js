import { safeStorage } from '../../shared/lib/storage.js';

const keyOf = (userId, examSlug) => `certprepper.cards.${userId}.${examSlug}`;

const isCount = value => Number.isInteger(value) && value >= 0;

/** A saved session only counts when it has the shape this code writes (the storage may hold anything). */
function validSession(value) {
  const counts = value?.counts;
  const selected = value?.selected;
  if (!selected || typeof selected !== 'object' || !counts) return null;
  if (!['seen', 'good', 'partial', 'wrong'].every(name => isCount(counts[name]))) return null;
  return {
    selected,
    number: Number.isInteger(value.number) ? value.number : null,
    answered: value.answered === true,
    counts,
  };
}

/**
 * The index card session of one person and exam, kept in the browser so that leaving the page (to edit a
 * question, or a reload) and coming back continues with the same cards and counts.
 */
export function createCardsStore(storage) {
  const store = safeStorage(storage);
  return {
    load(userId, examSlug) {
      try {
        return validSession(JSON.parse(store.get(keyOf(userId, examSlug))));
      } catch {
        return null;
      }
    },
    save: (userId, examSlug, session) => store.set(keyOf(userId, examSlug), JSON.stringify(session)),
    clear: (userId, examSlug) => store.remove(keyOf(userId, examSlug)),
  };
}

export const cardsStore = createCardsStore({
  getItem: key => globalThis.sessionStorage.getItem(key),
  setItem: (key, value) => globalThis.sessionStorage.setItem(key, value),
  removeItem: key => globalThis.sessionStorage.removeItem(key),
});
