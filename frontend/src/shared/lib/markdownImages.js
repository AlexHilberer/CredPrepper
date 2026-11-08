const IMAGE = /!\[([^\]]*)\]\(((?:\/api\/media\/|\/api\/uploads\/|\/api\/imports\/[0-9a-f]+\/images\/)[^)\s]+)\)/g;

/** The app's own images (uploads, exam pictures and staged import pictures) in a Markdown text, in order. */
export function listImages(markdown) {
  return [...(markdown ?? '').matchAll(IMAGE)].map(match => ({ alt: match[1], url: match[2], index: match.index }));
}

/** The text with the image that starts at `index` pointing at `url`. */
export function replaceImageUrl(markdown, index, url) {
  const match = new RegExp(IMAGE.source, 'y');
  match.lastIndex = index;
  const found = match.exec(markdown);
  if (!found) return markdown;
  return `${markdown.slice(0, index)}![${found[1]}](${url})${markdown.slice(index + found[0].length)}`;
}

/** The text as alternating text and image parts (always starting and ending with text); joining them gives the text back. */
export function splitSegments(markdown) {
  const text = markdown ?? '';
  const segments = [];
  let from = 0;
  for (const image of listImages(text)) {
    segments.push({ type: 'text', text: text.slice(from, image.index) });
    const raw = `![${image.alt}](${image.url})`;
    segments.push({ type: 'image', raw, url: image.url, alt: image.alt });
    from = image.index + raw.length;
  }
  segments.push({ type: 'text', text: text.slice(from) });
  return segments;
}

export function joinSegments(segments) {
  return segments.map(segment => (segment.type === 'text' ? segment.text : segment.raw)).join('');
}
