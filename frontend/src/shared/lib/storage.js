/**
 * Wraps a Web Storage object so reading, writing and removing never throw (private mode or blocked
 * storage); `get` gives null on a failure, and `onError(operation, error)` hears of each failure.
 */
export function safeStorage(storage, onError = () => {}) {
  const guard = (operation, fallback, task) => {
    try {
      return task();
    } catch (error) {
      onError(operation, error);
      return fallback;
    }
  };
  return {
    get: key => guard('get', null, () => storage.getItem(key)),
    set: (key, value) => guard('set', undefined, () => storage.setItem(key, value)),
    remove: key => guard('remove', undefined, () => storage.removeItem(key)),
  };
}
