import { useMemo } from 'react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';

DOMPurify.addHook('afterSanitizeAttributes', node => {
  if (node.tagName === 'A') {
    node.setAttribute('target', '_blank');
    node.setAttribute('rel', 'noopener noreferrer');
  }
});

export default function RichText({ markdown, html, className = '' }) {
  const safeHtml = useMemo(
    () => DOMPurify.sanitize(html ?? marked.parse(markdown || '')),
    [markdown, html],
  );
  return <div className={`rich-text ${className}`} dangerouslySetInnerHTML={{ __html: safeHtml }} />;
}
