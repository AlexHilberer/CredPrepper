import { CONTEXT_LABELS } from '../../domain/question/questionTypes.js';
import Segmented from '../../shared/ui/Segmented.jsx';
import { Field } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';

const MODES = { none: 'None', existing: 'Use existing', new: 'Write new' };
const KIND_LABELS = { case_study: 'Case study', scenario: 'Scenario' };

export default function PanelPicker({ draft, update, panels, errors }) {
  const setNewPanel = patch => update({ newPanel: { ...draft.newPanel, ...patch } });
  return (
    <div className="editor-group">
      <Segmented
        label="Case study or scenario"
        options={Object.entries(MODES).map(([mode, label]) => ({
          value: mode,
          label,
          isDisabled: mode === 'existing' && panels.length === 0,
        }))}
        value={draft.panelMode}
        onChange={panelMode => update({ panelMode })}
      />
      {draft.panelMode === 'existing' && (
        <Field id="editor-panel-id" label="Pick one" error={errors.panel_id} isRequired>
          {control => (
            <select {...control} value={draft.panelId} onChange={event => update({ panelId: event.target.value })}>
              <option value="">Choose…</option>
              {Object.entries(CONTEXT_LABELS)
                .filter(([kind]) => kind !== 'none')
                .map(([kind, groupLabel]) => (
                  <optgroup key={kind} label={groupLabel}>
                    {panels
                      .filter(panel => panel.kind === kind)
                      .map(panel => (
                        <option key={panel.id} value={panel.id}>
                          {panel.title}
                        </option>
                      ))}
                  </optgroup>
                ))}
            </select>
          )}
        </Field>
      )}
      {draft.panelMode === 'new' && (
        <>
          <Field label="Kind" isRequired>
            {control => (
              <select
                {...control}
                value={draft.newPanel.kind}
                onChange={event => setNewPanel({ kind: event.target.value })}
              >
                {Object.entries(KIND_LABELS).map(([kind, label]) => (
                  <option key={kind} value={kind}>
                    {label}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field id="editor-panel-title" label="Title" error={errors['new_panel.title']} isRequired>
            {control => (
              <input
                {...control}
                className="editor-input"
                value={draft.newPanel.title}
                onChange={event => setNewPanel({ title: event.target.value })}
              />
            )}
          </Field>
          <MarkdownField
            id="editor-panel-text"
            label="Text"
            value={draft.newPanel.markdown}
            onChange={markdown => setNewPanel({ markdown })}
            error={errors['new_panel.markdown']}
            rows={8}
            isRequired
            hasPreview={false}
          />
        </>
      )}
    </div>
  );
}
