/**
 * A short plain-text preview of Markdown for lists: pictures become `imageMarker`, then either
 * Markdown marks are dropped or (`stripHtml`) HTML tags are.
 */
export function preview(text, length = 140, { stripHtml = false, imageMarker = '[image]' } = {}) {
  const plain = String(text ?? '')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, imageMarker)
    .replace(stripHtml ? /<[^>]+>/g : /[#*_`>|]/g, stripHtml ? ' ' : '')
    .replace(/\s+/g, ' ')
    .trim();
  return plain.length > length ? `${plain.slice(0, length).trimEnd()}…` : plain;
}
