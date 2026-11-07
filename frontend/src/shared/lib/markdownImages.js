const IMAGE = /!\[([^\]]*)\]\(((?:\/api\/media\/|\/api\/uploads\/)[^)\s]+)\)/g;

/** The app's own images in a Markdown text, in order. */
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
