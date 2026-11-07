import { describe, expect, it } from 'vitest';
import { listImages, replaceImageUrl } from './markdownImages.js';

const text = 'a ![one](/api/uploads/x.png) b ![two](/api/media/p/e/images/y.jpg) ![out](https://e.com/z.png)';

describe('listImages', () => {
  it('finds only the app images, with their position', () => {
    const images = listImages(text);
    expect(images.map(image => image.url)).toEqual(['/api/uploads/x.png', '/api/media/p/e/images/y.jpg']);
    expect(images[0]).toMatchObject({ alt: 'one', index: 2 });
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
