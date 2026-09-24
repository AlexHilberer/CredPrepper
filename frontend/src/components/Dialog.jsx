import { useEffect, useId } from 'react';

/** Modal shell; children render the `.dialog-body` and `.dialog-footer`. */
export default function Dialog({ title, onClose, isBusy = false, children }) {
  const titleId = useId();

  useEffect(() => {
    const closeOnEscape = event => event.key === 'Escape' && !isBusy && onClose();
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [onClose, isBusy]);

  return (
    <div className="dialog-backdrop" onMouseDown={event => event.target === event.currentTarget && !isBusy && onClose()}>
      <section className="dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <header className="dialog-header">
          <h2 id={titleId} className="panel-title">{title}</h2>
          <button type="button" className="row-remove" onClick={onClose} disabled={isBusy} aria-label="Close">×</button>
        </header>
        {children}
      </section>
    </div>
  );
}
