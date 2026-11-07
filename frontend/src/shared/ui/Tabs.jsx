import { useRef } from 'react';
import { nextTabIndex } from '../lib/tabKeys.js';

/** Props for the element that shows the active tab's content. */
export const tabPanelProps = (idPrefix, activeId) => ({
  role: 'tabpanel',
  id: `${idPrefix}-panel`,
  'aria-labelledby': `${idPrefix}-tab-${activeId}`,
  tabIndex: 0,
});

/** Tab strip with roving tabindex and arrow keys; `tabs` are `{ id, label }`, pair it with `tabPanelProps`. */
export default function Tabs({ idPrefix, label, tabs, activeId, onChange }) {
  const buttons = useRef([]);

  function handleKey(event, index) {
    const target = nextTabIndex(event.key, index, tabs.length);
    if (target === null) return;
    event.preventDefault();
    buttons.current[target]?.focus();
    onChange(tabs[target].id);
  }

  return (
    <div className="segmented review-tabs" role="tablist" aria-label={label}>
      {tabs.map((tab, index) => (
        <button
          key={tab.id}
          ref={element => {
            buttons.current[index] = element;
          }}
          type="button"
          role="tab"
          id={`${idPrefix}-tab-${tab.id}`}
          aria-selected={tab.id === activeId}
          aria-controls={`${idPrefix}-panel`}
          tabIndex={tab.id === activeId ? 0 : -1}
          className={tab.id === activeId ? 'is-active' : ''}
          onClick={() => onChange(tab.id)}
          onKeyDown={event => handleKey(event, index)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
