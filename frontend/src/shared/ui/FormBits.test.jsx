import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { DialogFooter, MoveButtons } from './FormBits.jsx';

describe('DialogFooter', () => {
  it('is Cancel plus a submit button, and shows the busy label while busy', () => {
    const idle = renderToStaticMarkup(<DialogFooter onClose={() => {}} submitLabel="Create" busyLabel="Creating…" />);
    expect(idle).toContain('Cancel');
    expect(idle).toContain('type="submit"');
    expect(idle).toContain('button-primary');
    const busy = renderToStaticMarkup(
      <DialogFooter onClose={() => {}} isBusy submitLabel="Create" busyLabel="Creating…" />,
    );
    expect(busy).toContain('Creating…');
    expect(busy.match(/disabled/g)).toHaveLength(2);
  });

  it('is a single Close button after the extra buttons without a submit label', () => {
    const markup = renderToStaticMarkup(
      <DialogFooter onClose={() => {}}>
        <button type="button">Extra</button>
      </DialogFooter>,
    );
    expect(markup.indexOf('Extra')).toBeLessThan(markup.indexOf('Close'));
    expect(markup).not.toContain('submit');
  });

  it('can submit without a form', () => {
    const markup = renderToStaticMarkup(
      <DialogFooter onClose={() => {}} submitLabel="Delete" tone="danger" onSubmit={() => {}} />,
    );
    expect(markup).toContain('button-danger');
    expect(markup).not.toContain('type="submit"');
  });
});

describe('MoveButtons', () => {
  it('disables up on the first row and down on the last, and names the row', () => {
    const first = renderToStaticMarkup(<MoveButtons index={0} count={2} name="Networking" onMove={() => {}} />);
    expect(first).toContain('aria-label="Move Networking up"');
    expect(first.match(/disabled/g)).toHaveLength(1);
    expect(first.indexOf('disabled')).toBeLessThan(first.indexOf('↑'));
    const last = renderToStaticMarkup(<MoveButtons index={1} count={2} onMove={() => {}} className="row-remove" />);
    expect(last).toContain('aria-label="Move down"');
    expect(last).toContain('row-remove');
    expect(last.indexOf('disabled')).toBeGreaterThan(last.indexOf('↑'));
  });
});
