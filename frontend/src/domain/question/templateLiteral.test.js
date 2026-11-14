import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { expect, test } from 'vitest';
import Template from './renderers/Template.jsx';

test('double braces that are not a blank stay literal text', () => {
  const html = renderToStaticMarkup(
    createElement(Template, {
      template: 'run: ${{ github.ref }} az {{verb}}',
      mode: 'code',
      renderBlank: id => (id === 'verb' ? '[blank]' : `{{${id}}}`),
    }),
  );
  expect(html).toContain('${{ github.ref }}');
  expect(html).toContain('[blank]');
});
