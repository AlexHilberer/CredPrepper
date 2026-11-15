import { safeStorage } from '../../shared/lib/storage.js';

const keyOf = (userId, examSlug) => `certprepper.exam.${userId}.${examSlug}`;

const FAILURES = {
  get: 'The exam in progress could not be read',
  set: 'The exam in progress could not be stored',
  remove: 'The exam in progress could not be cleared',
};

// Read at call time so a storage that appears or changes later is honoured.
const storage = () => safeStorage(localStorage, (operation, error) => console.warn(FAILURES[operation], error));

/**
 * The exam in progress, kept in the browser so a reload continues it (the timer runs on a deadline,
 * not on this page).
 */
export function loadSession(userId, examSlug) {
  const text = storage().get(keyOf(userId, examSlug));
  try {
    const saved = text ? JSON.parse(text) : null;
    return Array.isArray(saved?.questions) && saved.phase ? saved : null;
  } catch (error) {
    console.warn(FAILURES.get, error);
    return null;
  }
}

export function saveSession(userId, examSlug, session) {
  storage().set(keyOf(userId, examSlug), JSON.stringify(session));
}

export function clearSession(userId, examSlug) {
  storage().remove(keyOf(userId, examSlug));
}
