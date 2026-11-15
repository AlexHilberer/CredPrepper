// @vitest-environment jsdom
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import RichText, { sanitize } from './RichText.jsx';

const parse = html => {
  const box = document.createElement('div');
  box.innerHTML = sanitize(html);
  return box;
};

describe('sanitize', () => {
  it('removes scripts, event handlers and javascript links', () => {
    expect(parse('<p>a</p><script>alert(1)</script>').querySelector('script')).toBeNull();
    const img = parse('<img src="/api/media/x.png" onerror="alert(1)">').querySelector('img');
    expect(img.hasAttribute('onerror')).toBe(false);
    expect(parse('<p onclick="alert(1)">a</p>').querySelector('p').hasAttribute('onclick')).toBe(false);
    expect(parse('<a href="javascript:alert(1)">x</a>').querySelector('a').hasAttribute('href')).toBe(false);
  });

  it.each([
    'style',
    'form',
    'input',
    'button',
    'select',
    'textarea',
    'iframe',
    'object',
    'embed',
    'link',
    'meta',
  ])('removes <%s>', tag => {
    const out = parse(`<p>keep</p><${tag}></${tag}>`);
    expect(out.querySelector(tag)).toBeNull();
    expect(out.textContent).toContain('keep');
  });

  it('removes style, action and formaction attributes', () => {
    const out = parse('<p style="color:red">a</p><a href="https://x.org" action="/x" formaction="/y">b</a>');
    expect(out.querySelector('p').hasAttribute('style')).toBe(false);
    const a = out.querySelector('a');
    expect(a.hasAttribute('action')).toBe(false);
    expect(a.hasAttribute('formaction')).toBe(false);
  });

  it('keeps only own and inline images', () => {
    expect(parse('<img src="http://evil.test/p.png">').querySelector('img')).toBeNull();
    expect(parse('<img src="https://evil.test/p.png">').querySelector('img')).toBeNull();
    expect(parse('<img src="/api/media/a.png">').querySelector('img')).not.toBeNull();
    expect(parse('<img src="data:image/png;base64,AAAA">').querySelector('img')).not.toBeNull();
  });

  it('opens links in a new tab without opener', () => {
    const a = parse('<a href="https://example.org">x</a>').querySelector('a');
    expect(a.getAttribute('target')).toBe('_blank');
    expect(a.getAttribute('rel')).toBe('noopener noreferrer');
  });

  it('leaves ordinary question HTML untouched', () => {
    const html =
      '<p>Text <strong>bold</strong> <a href="https://example.org/p" rel="noopener noreferrer" target="_blank">link</a></p>' +
      '<ul><li>one</li><li>two</li></ul><pre><code>x = 1</code></pre>' +
      '<table><thead><tr><th>A</th></tr></thead><tbody><tr><td>1</td></tr></tbody></table>';
    expect(sanitize(html)).toBe(html);
  });
});

describe('RichText', () => {
  it('renders markdown as sanitised HTML', () => {
    const markup = renderToStaticMarkup(
      <RichText markdown={'**bold** and [site](https://example.org)\n\n- a\n- b\n\n<script>x()</script>'} className="q" />
    );
    expect(markup).toContain('class="rich-text q"');
    expect(markup).toContain('<strong>bold</strong>');
    expect(markup).toContain('<li>a</li>');
    expect(markup).toContain('href="https://example.org"');
    expect(markup).not.toContain('<script');
  });

  it('prefers ready HTML over markdown', () => {
    const markup = renderToStaticMarkup(<RichText markdown="ignored" html="<em>ready</em>" />);
    expect(markup).toContain('<em>ready</em>');
    expect(markup).not.toContain('ignored');
  });
});
