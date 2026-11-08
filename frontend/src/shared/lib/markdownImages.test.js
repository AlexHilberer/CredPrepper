import { describe, expect, it } from 'vitest';
import { joinSegments, listImages, replaceImageUrl, splitSegments } from './markdownImages.js';

const text = 'a ![one](/api/uploads/x.png) b ![two](/api/media/p/e/images/y.jpg) ![out](https://e.com/z.png)';

describe('listImages', () => {
  it('finds only the app images, with their position', () => {
    const images = listImages(text);
    expect(images.map(image => image.url)).toEqual(['/api/uploads/x.png', '/api/media/p/e/images/y.jpg']);
    expect(images[0]).toMatchObject({ alt: 'one', index: 2 });
  });

  it('also finds the staged pictures of an import', () => {
    expect(listImages('![f](/api/imports/ab12/images/c3.jpg)').map(image => image.url)).toEqual([
      '/api/imports/ab12/images/c3.jpg',
    ]);
  });

  it('handles empty text', () => {
    expect(listImages(undefined)).toEqual([]);
  });
});

describe('replaceImageUrl', () => {
  it('changes one link and keeps the rest', () => {
    const [, second] = listImages(text);
    expect(replaceImageUrl(text, second.index, '/api/uploads/new.png')).toBe(
      'a ![one](/api/uploads/x.png) b ![two](/api/uploads/new.png) ![out](https://e.com/z.png)',
    );
  });

  it('leaves the text alone when nothing starts at the index', () => {
    expect(replaceImageUrl(text, 0, '/api/uploads/new.png')).toBe(text);
  });
});

describe('splitSegments', () => {
  it('alternates text and images, always starting and ending with text', () => {
    const parts = splitSegments('![a](/api/uploads/1.png)![b](/api/uploads/2.png)');
    expect(parts.map(part => part.type)).toEqual(['text', 'image', 'text', 'image', 'text']);
  });

  it('joins back to exactly the same text', () => {
    for (const sample of [text, '', 'plain', '\n![x](/api/media/a/b/images/c.jpg)\n']) {
      expect(joinSegments(splitSegments(sample))).toBe(sample);
    }
  });

  it('keeps outside links as text', () => {
    expect(splitSegments('![o](https://e.com/z.png)')).toEqual([{ type: 'text', text: '![o](https://e.com/z.png)' }]);
  });
});
