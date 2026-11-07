/** Rounds an axis maximum up so its four steps are 1, 2 or 5 times a power of ten. */
export function niceMax(value) {
  if (value <= 4) return 4;
  const magnitude = 10 ** Math.floor(Math.log10(value / 4));
  return 4 * [1, 2, 5, 10].map(factor => factor * magnitude).find(step => step * 4 >= value);
}
