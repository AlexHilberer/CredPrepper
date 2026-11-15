import { describe, expect, it } from 'vitest';
import { preview } from './textPreview.js';

describe('preview', () => {
  it('flattens Markdown and shortens long stems', () => {
    expect(preview('## Pick\n\n**one** ![x](/a.png) now')).toBe('Pick one [image] now');
    expect(preview('a'.repeat(200), 10)).toBe('aaaaaaaaaa…');
  });
});

describe('preview options', () => {
  it('can strip HTML tags and name pictures differently', () => {
    const options = { stripHtml: true, imageMarker: '[picture]' };
    expect(preview('Which  service?\n\n![exhibit](images/a.png) <b>Pick</b> one', 160, options)).toBe(
      'Which service? [picture] Pick one',
    );
    expect(preview('# kept <b>x</b>', 160, { stripHtml: true })).toBe('# kept x');
    expect(preview(null, 10, options)).toBe('');
  });
});
