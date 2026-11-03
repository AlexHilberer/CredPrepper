import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import Icon, { ICON_NAMES } from './Icon.jsx';

describe('Icon', () => {
  it('draws every named icon as a decorative svg with at least one path', () => {
    for (const name of ICON_NAMES) {
      const markup = renderToStaticMarkup(<Icon name={name} />);
      expect(markup, name).toContain('<svg');
      expect(markup, name).toContain('aria-hidden="true"');
      expect(markup, name).toContain('<path');
    }
  });

  it('draws nothing for an unknown name and takes an extra class', () => {
    expect(renderToStaticMarkup(<Icon name="nope" />)).toBe('');
    expect(renderToStaticMarkup(<Icon name="plus" className="big" />)).toContain('class="icon big"');
  });
});
