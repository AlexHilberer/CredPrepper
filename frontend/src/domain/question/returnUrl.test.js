import { describe, expect, it } from 'vitest';
import { returnUrl } from './returnUrl.js';

describe('returnUrl', () => {
  it('keeps the page and filters and adds the question to focus', () => {
    expect(returnUrl({ pathname: '/ms/az-900/questions', search: '?page=3&tag=vnet' }, 12)).toBe(
      '/ms/az-900/questions?page=3&tag=vnet&focus=12',
    );
  });

  it('replaces an earlier focus and works without a query', () => {
    expect(returnUrl({ pathname: '/p/e/questions', search: '?focus=5' }, 9)).toBe('/p/e/questions?focus=9');
    expect(returnUrl({ pathname: '/p/e/questions', search: '' }, 9)).toBe('/p/e/questions?focus=9');
  });
});
