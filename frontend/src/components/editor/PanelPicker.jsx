import { CONTEXT_LABELS } from '../../questionTypes.js';
import { Field } from './FormBits.jsx';
import MarkdownField from './MarkdownField.jsx';

const MODES = { none: 'none', existing: 'use existing', new: 'write new' };
const KIND_LABELS = { case_study: 'case study', scenario: 'scenario' };

export default function PanelPicker({ draft, update, panels, errors }) {
  const setNewPanel = patch => update({ newPanel: { ...draft.newPanel, ...patch } });
  return (
    <fieldset className="editor-section">
      <legend>case study / scenario</legend>
      <div className="segmented" role="radiogroup" aria-label="Case study or scenario">
        {Object.entries(MODES).map(([mode, label]) => (
          <label key={mode} className={draft.panelMode === mode ? 'is-active' : ''}>
            <input type="radio" name="panel-mode" value={mode} checked={draft.panelMode === mode} onChange={() => update({ panelMode: mode })} disabled={mode === 'existing' && panels.length === 0} />
            {label}
          </label>
        ))}
      </div>
      {draft.panelMode === 'existing' && (
        <Field label="pick one" error={errors.panel_id} isRequired>
          <select value={draft.panelId} onChange={event => update({ panelId: event.target.value })} aria-label="Existing case study or scenario">
            <option value="">Choose…</option>
            {Object.entries(CONTEXT_LABELS).filter(([kind]) => kind !== 'none').map(([kind, groupLabel]) => (
              <optgroup key={kind} label={groupLabel}>
                {panels.filter(panel => panel.kind === kind).map(panel => <option key={panel.id} value={panel.id}>{panel.title}</option>)}
              </optgroup>
            ))}
          </select>
        </Field>
      )}
      {draft.panelMode === 'new' && (
        <>
          <Field label="kind" isRequired>
            <select value={draft.newPanel.kind} onChange={event => setNewPanel({ kind: event.target.value })} aria-label="Kind">
              {Object.entries(KIND_LABELS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}
            </select>
          </Field>
          <Field label="title" error={errors['new_panel.title']} isRequired>
            <input className="editor-input" value={draft.newPanel.title} onChange={event => setNewPanel({ title: event.target.value })} aria-label="Title" />
          </Field>
          <MarkdownField label="text" value={draft.newPanel.markdown} onChange={markdown => setNewPanel({ markdown })} error={errors['new_panel.markdown']} rows={8} isRequired />
        </>
      )}
    </fieldset>
  );
}
