import { useMemo } from 'react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';

const SAFE_IMAGE = /^(\/api\/|data:image\/)/i;
const CONFIG = {
  FORBID_TAGS: ['style', 'form', 'input', 'button', 'select', 'textarea', 'iframe', 'object', 'embed', 'link', 'meta'],
  FORBID_ATTR: ['style', 'action', 'formaction'],
};

// Remote images would let a question author track readers, so only our own and inline images stay.
DOMPurify.addHook('afterSanitizeAttributes', node => {
  if (node.tagName === 'A') {
    node.setAttribute('target', '_blank');
    node.setAttribute('rel', 'noopener noreferrer');
  }
  if (node.tagName === 'IMG' && !SAFE_IMAGE.test((node.getAttribute('src') || '').trim())) node.remove();
});

export function sanitize(html) {
  return DOMPurify.sanitize(html, CONFIG);
}

export default function RichText({ markdown, html, className = '' }) {
  const safeHtml = useMemo(() => sanitize(html ?? marked.parse(markdown || '')), [markdown, html]);
  return <div className={`rich-text ${className}`} dangerouslySetInnerHTML={{ __html: safeHtml }} />;
}
