const NON_TEXT_INPUTS = ['checkbox', 'radio', 'button', 'submit', 'reset', 'file', 'range', 'color'];

/** Whether the element takes typed text, so a pasted picture belongs to it. */
export function isTextField(element) {
  if (!element) return false;
  if (element.isContentEditable || element.tagName === 'TEXTAREA') return true;
  return element.tagName === 'INPUT' && !NON_TEXT_INPUTS.includes((element.type ?? 'text').toLowerCase());
}

export function clipboardImage(clipboardData) {
  return [...(clipboardData?.files ?? [])].find(file => file.type.startsWith('image/')) ?? null;
}

/** A picture pasted while no text field has the focus goes to the assistant; in a text field it stays with that field. */
export const shouldCatchPaste = event => Boolean(clipboardImage(event.clipboardData)) && !isTextField(event.target);
