export function nextId(prefix, existing) {
  let number = existing.length + 1;
  while (existing.some(item => item.id === `${prefix}_${number}`)) number += 1;
  return `${prefix}_${number}`;
}

export function insertAt(text, position, snippet) {
  return text.slice(0, position) + snippet + text.slice(position);
}

export function replaceAt(list, index, value) {
  return list.map((item, position) => (position === index ? value : item));
}

export function removeAt(list, index) {
  return list.filter((_, position) => position !== index);
}

export function removePlaceholder(template, id) {
  return template.replaceAll(`{{${id}}}`, '');
}

/**
 * A copy of the list with the item at `index` moved by `offset` places, or the same list when it
 * would fall off an end.
 */
export function move(list, index, offset) {
  const target = index + offset;
  if (target < 0 || target >= list.length) return list;
  const next = [...list];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}
