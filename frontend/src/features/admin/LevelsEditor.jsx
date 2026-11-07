import { useState } from 'react';
import { api } from '../../shared/lib/api.js';

let nextKey = 0;
const entryOf = (name, was) => ({ key: nextKey++, name, was });
const entriesOf = levels => levels.map(name => entryOf(name, name));

/**
 * Edits a provider's ordered levels; a renamed level keeps its exams through `was`, a removed one
 * moves its exams to Other.
 */
export default function LevelsEditor({ provider, onSaved }) {
  const [entries, setEntries] = useState(() => entriesOf(provider.levels ?? []));
  const [state, setState] = useState({ isSaving: false, error: null });
  const isChanged = JSON.stringify(entries.map(entry => entry.name)) !== JSON.stringify(provider.levels ?? []);

  const change = (index, patch) =>
    setEntries(current => current.map((entry, position) => (position === index ? { ...entry, ...patch } : entry)));
  const move = (index, step) =>
    setEntries(current => {
      const next = [...current];
      [next[index], next[index + step]] = [next[index + step], next[index]];
      return next;
    });

  async function save() {
    setState({ isSaving: true, error: null });
    try {
      await api.updateProviderLevels(
        provider.slug,
        entries.map(entry => ({ name: entry.name, was: entry.was })),
      );
      setState({ isSaving: false, error: null });
      onSaved();
    } catch (error) {
      setState({ isSaving: false, error: error.message });
    }
  }

  return (
    <div className="levels-editor">
      <h3 className="levels-title">
        Levels <span className="hint">lowest first; the exam list shows one accordion per level</span>
      </h3>
      <ul className="levels-list">
        {entries.map((entry, index) => (
          <li key={entry.key}>
            <input
              className="editor-input"
              value={entry.name}
              onChange={event => change(index, { name: event.target.value })}
              aria-label={`Level ${index + 1} name`}
              maxLength={40}
            />
            <button
              type="button"
              className="row-remove"
              onClick={() => move(index, -1)}
              disabled={index === 0}
              aria-label="Move up"
              title="Move up"
            >
              ↑
            </button>
            <button
              type="button"
              className="row-remove"
              onClick={() => move(index, 1)}
              disabled={index === entries.length - 1}
              aria-label="Move down"
              title="Move down"
            >
              ↓
            </button>
            <button
              type="button"
              className="row-remove"
              onClick={() => setEntries(current => current.filter((_, position) => position !== index))}
              aria-label="Remove level"
              title="Remove level"
            >
              ×
            </button>
          </li>
        ))}
      </ul>
      <div className="levels-actions">
        <button
          type="button"
          className="add-button"
          onClick={() => setEntries(current => [...current, entryOf('', '')])}
          disabled={entries.length >= 8}
        >
          + Level
        </button>
        <button
          type="button"
          className="button button-primary"
          onClick={save}
          disabled={!isChanged || state.isSaving || entries.some(entry => !entry.name.trim())}
        >
          {state.isSaving ? 'Saving…' : 'Save levels'}
        </button>
        {state.error && (
          <span className="field-error" role="alert">
            {state.error}
          </span>
        )}
      </div>
    </div>
  );
}
