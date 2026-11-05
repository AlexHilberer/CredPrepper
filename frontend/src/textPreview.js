/** A short plain-text preview of a Markdown stem for lists. */
export function preview(stem, length = 140) {
  const text = stem
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '[image]')
    .replace(/[#*_`>|]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  return text.length > length ? `${text.slice(0, length).trimEnd()}…` : text;
}
