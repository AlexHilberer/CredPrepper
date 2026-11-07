import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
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
