import { useNotify } from '../shared/session/notify.jsx';

const ICONS = { success: '✓', error: '!', slow: '…', info: 'i' };

/** The banners of the current session, stacked under the app bar; a failure is announced at once, the rest politely. */
export default function Banners() {
  const { banners, dismiss } = useNotify();
  if (!banners.length) return null;
  return (
    <div className="banners" role="region" aria-label="Notifications">
      {banners.map(banner => (
        <div
          key={banner.id}
          className={`banner banner-${banner.tone}`}
          role={banner.tone === 'error' ? 'alert' : 'status'}
        >
          <span className="banner-icon" aria-hidden="true">
            {ICONS[banner.tone]}
          </span>
          <p>{banner.text}</p>
          {banner.tone === 'slow' && <span className="spinner banner-spinner" aria-hidden="true" />}
          <button
            type="button"
            className="icon-button"
            onClick={() => dismiss(banner.id)}
            aria-label="Close this message"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
