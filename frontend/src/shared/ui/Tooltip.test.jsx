import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import Tooltip from './Tooltip.jsx';

describe('Tooltip', () => {
  it('gives its button a description that holds the text', () => {
    const markup = renderToStaticMarkup(
      <Tooltip text="Hide this question for yourself.">
        <button type="button">Hide</button>
      </Tooltip>,
    );
    const id = markup.match(/aria-describedby="([^"]+)"/)[1];
    expect(markup).toContain(`id="${id}"`);
    expect(markup).toContain('role="tooltip"');
    expect(markup).toContain('Hide this question for yourself.');
  });
});
