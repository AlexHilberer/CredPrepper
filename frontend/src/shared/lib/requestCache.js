const CACHE_TTL_MS = 5 * 60 * 1000;

// Reads that change rarely and are the same for every request of a session; everything else always goes to the server.
const CACHEABLE =
  /^\/api\/(providers\/?|providers\/[^/?]+\/exams\/?|exams\/?|exams\/[^/?]+\/?|exams\/[^/?]+\/questions\/?)(\?.*)?$/;
// Writes that never change what the cached reads show.
const HARMLESS_WRITES = new RegExp(
  '^/api/(' +
    [
      'auth/(?!login|logout)',
      'exams/[^/]+/(progress|attempts|exam|exports|checks|study|questions/similar)/',
      'questions/[^/]+/(flags|check)/',
      'imports/([^/]+/(start|bulk|items)/|$)',
      'flags/(seen/|[^/]+/[^/]+/$)',
      'users/',
    ].join('|') +
    ')',
);

// A list narrowed by what the person did (tags, mark, memory) changes with every answer.
const PERSONAL = /[?&](tag|marked|memory)=/;

export const isCacheable = path => CACHEABLE.test(path) && !PERSONAL.test(path);

export const invalidates = (path, method) => method !== 'GET' && !HARMLESS_WRITES.test(path);

/** Answers to recent reads, kept in memory for a few minutes and dropped by any write that could change them. */
export function createCache({ ttl = CACHE_TTL_MS, now = Date.now } = {}) {
  const entries = new Map();
  let generation = 0;
  return {
    generation: () => generation,
    get(path) {
      const entry = entries.get(path);
      if (!entry) return undefined;
      if (now() - entry.at > ttl) {
        entries.delete(path);
        return undefined;
      }
      return structuredClone(entry.data);
    },
    // A read that started before a clear may carry stale data, so its generation no longer matches.
    set(path, data, readGeneration = generation) {
      if (readGeneration !== generation) return;
      entries.set(path, { at: now(), data: structuredClone(data) });
    },
    clear() {
      generation += 1;
      entries.clear();
    },
  };
}
