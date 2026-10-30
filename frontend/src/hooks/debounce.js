/** Calls `callback` with the last value once `call` has been quiet for `delay` ms; `cancel` drops a pending call. */
export function createDebouncer(callback, delay) {
  let timer = null;
  return {
    call(value) {
      clearTimeout(timer);
      timer = setTimeout(() => callback(value), delay);
    },
    cancel() {
      clearTimeout(timer);
    },
  };
}
