const WRAPS = { bold: '**', italic: '*', code: '`' };
const PREFIXES = { bullet: () => '- ', numbered: index => `${index + 1}. `, quote: () => '> ' };
const PREFIX_PATTERN = { bullet: /^- /, numbered: /^\d+\. /, quote: /^> / };

function wrap(text, start, end, mark) {
  const before = text.slice(0, start);
  const selected = text.slice(start, end);
  const after = text.slice(end);
  if (before.endsWith(mark) && after.startsWith(mark)) {
    return {
      text: before.slice(0, -mark.length) + selected + after.slice(mark.length),
      start: start - mark.length,
      end: end - mark.length,
    };
  }
  return { text: before + mark + selected + mark + after, start: start + mark.length, end: end + mark.length };
}

function prefixLines(text, start, end, kind) {
  const lineStart = text.lastIndexOf('\n', start - 1) + 1;
  const lineEnd = text.indexOf('\n', end) === -1 ? text.length : text.indexOf('\n', end);
  const lines = text.slice(lineStart, lineEnd).split('\n');
  const pattern = PREFIX_PATTERN[kind];
  const isOn = lines.every(line => pattern.test(line));
  const changed = lines.map((line, index) =>
    isOn ? line.replace(pattern, '') : PREFIXES[kind](index) + line.replace(pattern, ''),
  );
  const block = changed.join('\n');
  return {
    text: text.slice(0, lineStart) + block + text.slice(lineEnd),
    start: lineStart,
    end: lineStart + block.length,
  };
}

function link(text, start, end) {
  const label = text.slice(start, end) || 'link text';
  const inserted = `[${label}](https://)`;
  const urlStart = start + label.length + 3;
  return {
    text: text.slice(0, start) + inserted + text.slice(end),
    start: urlStart,
    end: urlStart + 'https://'.length,
  };
}

/** Applies a formatting `kind` (bold, italic, code, bullet, numbered, quote, link) to a selection; returns the new text and selection. */
export function applyFormat(text, start, end, kind) {
  if (WRAPS[kind]) return wrap(text, start, end, WRAPS[kind]);
  if (PREFIXES[kind]) return prefixLines(text, start, end, kind);
  if (kind === 'link') return link(text, start, end);
  throw new Error(`Unknown format: ${kind}`);
}
