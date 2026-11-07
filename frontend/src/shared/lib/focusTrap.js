export const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), ' +
  'select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Index to focus when Tab leaves either end of `count` focusable elements, or null to let the browser move on. */
export function trapTarget(index, count, isShift) {
  if (count === 0) return -1;
  if (isShift && index <= 0) return count - 1;
  if (!isShift && index === count - 1) return 0;
  return null;
}
