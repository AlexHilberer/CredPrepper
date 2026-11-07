const keyOf = (userId, examSlug) => `certprepper.exam.${userId}.${examSlug}`;

/**
 * The exam in progress, kept in the browser so a reload continues it (the timer runs on a deadline,
 * not on this page).
 */
export function loadSession(userId, examSlug) {
  try {
    const text = localStorage.getItem(keyOf(userId, examSlug));
    const saved = text ? JSON.parse(text) : null;
    return Array.isArray(saved?.questions) && saved.phase ? saved : null;
  } catch (error) {
    console.warn('The exam in progress could not be read', error);
    return null;
  }
}

export function saveSession(userId, examSlug, session) {
  try {
    localStorage.setItem(keyOf(userId, examSlug), JSON.stringify(session));
  } catch (error) {
    console.warn('The exam in progress could not be stored', error);
  }
}

export function clearSession(userId, examSlug) {
  try {
    localStorage.removeItem(keyOf(userId, examSlug));
  } catch (error) {
    console.warn('The exam in progress could not be cleared', error);
  }
}
