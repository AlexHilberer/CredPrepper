/** Hands out a check per request that turns false once a newer request started or `cancel` was called. */
export function createLatest() {
  let current = 0;
  return {
    begin() {
      current += 1;
      const mine = current;
      return () => mine === current;
    },
    cancel() {
      current += 1;
    },
  };
}
