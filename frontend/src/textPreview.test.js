import { describe, expect, it } from 'vitest';
import { preview } from './textPreview.js';

describe('preview', () => {
  it('flattens Markdown and shortens long stems', () => {
    expect(preview('## Pick\n\n**one** ![x](/a.png) now')).toBe('Pick one [image] now');
    expect(preview('a'.repeat(200), 10)).toBe('aaaaaaaaaa…');
  });
});
