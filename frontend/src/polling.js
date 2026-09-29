export const RETRY_MS = 4000;
export const BUILD_TIMEOUT_MS = 15 * 60 * 1000;

/** Calls `check` until it returns something, or gives up (timeout, or the caller no longer cares). */
export async function pollUntil(check, { sleep, isCancelled = () => false, now = Date.now, timeoutMs = BUILD_TIMEOUT_MS, retryMs = RETRY_MS }) {
  const deadline = now() + timeoutMs;
  while (!isCancelled()) {
    try {
      const result = await check();
      if (result) return result;
    } catch {
      // A failed check (network blip, server waking up) is asked again on the next round.
    }
    if (now() > deadline) return null;
    await sleep(retryMs);
  }
  return null;
}

export const pause = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
