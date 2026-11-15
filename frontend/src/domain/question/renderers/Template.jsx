import { Fragment } from 'react';

const PLACEHOLDER = /(\{\{[^{}]+\}\})/g;

/** A template with its `{{id}}` blanks drawn by `renderBlank(id)`; a blank it returns nothing for stays as written. */
export default function Template({ template, mode, renderBlank }) {
  const Tag = mode === 'code' ? 'pre' : 'div';
  return (
    <Tag className={`template template-${mode || 'prose'}`}>
      {template.split(PLACEHOLDER).map((part, index) => {
        const match = /^\{\{([^{}]+)\}\}$/.exec(part);
        return <Fragment key={index}>{(match && renderBlank(match[1])) ?? part}</Fragment>;
      })}
    </Tag>
  );
}
