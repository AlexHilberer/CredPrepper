/** How far to move a box spanning left..right sideways to keep it inside 0..width with a margin; 0 when it fits. */
export const clampShift = (left, right, width, margin = 8) =>
  left < margin ? margin - left : Math.min(0, width - margin - right);
