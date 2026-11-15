import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import ProgressBar from './ProgressBar.jsx';

describe('ProgressBar', () => {
  it('shows the share done with the numbers for assistive technology', () => {
    const markup = renderToStaticMarkup(<ProgressBar done={1} total={4} label="Uploading" />);
    expect(markup).toContain('role="progressbar"');
    expect(markup).toContain('aria-label="Uploading"');
    expect(markup).toContain('aria-valuenow="1"');
    expect(markup).toContain('aria-valuemax="4"');
    expect(markup).toContain('width:25%');
    expect(markup).not.toContain('is-indeterminate');
  });

  it('caps at 100% and is indeterminate without a total', () => {
    expect(renderToStaticMarkup(<ProgressBar done={9} total={4} />)).toContain('width:100%');
    const unknown = renderToStaticMarkup(<ProgressBar done={0} total={0} label="Reading" />);
    expect(unknown).toContain('is-indeterminate');
    expect(unknown).not.toContain('aria-valuenow');
  });
});
