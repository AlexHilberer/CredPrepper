import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import StackedBar from './StackedBar.jsx';

describe('StackedBar', () => {
  it('draws each part as its share of the total and describes them in words', () => {
    const markup = renderToStaticMarkup(
      <StackedBar
        label="Practice"
        total={10}
        segments={[
          { value: 4, tone: 'success', label: 'correct' },
          { value: 1, tone: 'danger', label: 'wrong' },
        ]}
      />,
    );
    expect(markup).toContain('width:40%');
    expect(markup).toContain('width:10%');
    expect(markup).toContain('stacked-success');
    expect(markup).toContain('stacked-danger');
    expect(markup).toContain('aria-label="Practice: 4 correct, 1 wrong of 10"');
  });

  it('draws nothing wide without a total', () => {
    const markup = renderToStaticMarkup(
      <StackedBar label="x" total={0} segments={[{ value: 3, tone: 'success', label: 'a' }]} />,
    );
    expect(markup).toContain('width:0%');
  });
});
