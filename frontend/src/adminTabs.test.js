import { describe, expect, it } from 'vitest';
import { ADMIN_TABS, tabFromParams } from './adminTabs.js';

describe('tabFromParams', () => {
  it('opens the overview by default and for unknown tabs', () => {
    expect(tabFromParams(new URLSearchParams(''))).toBe('overview');
    expect(tabFromParams(new URLSearchParams('tab=nope'))).toBe('overview');
  });

  it('opens every named tab', () => {
    for (const tab of ADMIN_TABS) expect(tabFromParams(new URLSearchParams(`tab=${tab.id}`))).toBe(tab.id);
  });
});
