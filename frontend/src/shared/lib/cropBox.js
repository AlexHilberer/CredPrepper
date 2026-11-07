export const MIN_SIZE = 8;

/** A box {x, y, width, height} in image pixels, kept inside the image and at least MIN_SIZE wide. */
export function clampBox(box, image) {
  const width = Math.min(Math.max(box.width, MIN_SIZE), image.width);
  const height = Math.min(Math.max(box.height, MIN_SIZE), image.height);
  return {
    x: Math.min(Math.max(box.x, 0), image.width - width),
    y: Math.min(Math.max(box.y, 0), image.height - height),
    width,
    height,
  };
}

/** The box after dragging `handle` (n, s, e, w, ne, nw, se, sw or move) by dx, dy image pixels. */
export function dragBox(box, handle, dx, dy, image) {
  if (handle === 'move') return clampBox({ ...box, x: box.x + dx, y: box.y + dy }, image);
  let left = box.x;
  let top = box.y;
  let right = box.x + box.width;
  let bottom = box.y + box.height;
  if (handle.includes('w')) left = Math.min(Math.max(left + dx, 0), right - MIN_SIZE);
  if (handle.includes('e')) right = Math.max(Math.min(right + dx, image.width), left + MIN_SIZE);
  if (handle.includes('n')) top = Math.min(Math.max(top + dy, 0), bottom - MIN_SIZE);
  if (handle.includes('s')) bottom = Math.max(Math.min(bottom + dy, image.height), top + MIN_SIZE);
  return { x: left, y: top, width: right - left, height: bottom - top };
}

/** A box from two corner points (a fresh drag on the picture). */
export function boxBetween(start, end, image) {
  const left = Math.min(Math.max(Math.min(start.x, end.x), 0), image.width);
  const right = Math.min(Math.max(Math.max(start.x, end.x), 0), image.width);
  const top = Math.min(Math.max(Math.min(start.y, end.y), 0), image.height);
  const bottom = Math.min(Math.max(Math.max(start.y, end.y), 0), image.height);
  return { x: left, y: top, width: right - left, height: bottom - top };
}

export function isWholeImage(box, image) {
  return box.x === 0 && box.y === 0 && box.width === image.width && box.height === image.height;
}

export function sameBox(first, second) {
  return (
    Boolean(first && second) &&
    ['x', 'y', 'width', 'height'].every(key => Math.round(first[key]) === Math.round(second[key]))
  );
}
