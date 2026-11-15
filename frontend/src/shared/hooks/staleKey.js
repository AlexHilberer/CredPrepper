/** The data on screen with the key of the query it answers; the same data object keeps its key. */
export const trackLoaded = (loaded, data, key) => (data === loaded.data ? loaded : { data, key });

/** Whether the data on screen answers an older query than `key`; reading the same query again is not stale. */
export const isStale = (loaded, data, key) => Boolean(data) && loaded.key !== key;
