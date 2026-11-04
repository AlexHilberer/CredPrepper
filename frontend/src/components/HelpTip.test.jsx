import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { EDITOR_HELP } from '../editorHelp.js';
import { TYPE_LABELS } from '../questionTypes.js';
import HelpTip from './HelpTip.jsx';

describe('HelpTip', () => {
  it('is a labelled button that points at its tooltip text', () => {
    const markup = renderToStaticMarkup(<HelpTip label="Explanation">Why it is right.</HelpTip>);
    expect(markup).toContain('aria-label="Help: Explanation"');
    expect(markup).toContain('role="tooltip"');
    expect(markup).toContain('Why it is right.');
    const id = markup.match(/aria-describedby="([^"]+)"/)[1];
    expect(markup).toContain(`id="${id}"`);
  });
});

describe('EDITOR_HELP', () => {
  it('explains every section and every answer type', () => {
    for (const key of ['question', 'explanation', 'panel']) expect(EDITOR_HELP[key].length, key).toBeGreaterThan(40);
    expect(Object.keys(EDITOR_HELP.answers).sort()).toEqual(Object.keys(TYPE_LABELS).sort());
  });
});
