/** How far to move a box spanning left..right sideways to keep it inside 0..width with a margin; 0 when it fits. */
export const clampShift = (left, right, width, margin = 8) =>
  left < margin ? margin - left : Math.min(0, width - margin - right);

/** True when a popover below its button runs off the screen bottom and fits above the button instead. */
export const opensAbove = ({ buttonTop, height, bottom, viewHeight, margin = 8 }) =>
  bottom > viewHeight - margin && buttonTop - margin >= height;
