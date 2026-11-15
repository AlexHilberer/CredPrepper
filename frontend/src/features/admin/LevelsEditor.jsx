import { useState } from 'react';
import useAction from '../../shared/hooks/useAction.js';
import { api } from '../../shared/lib/api.js';
import { move, removeAt, replaceAt } from '../../shared/lib/listOps.js';
import { MoveButtons, RemoveButton } from '../../shared/ui/FormBits.jsx';

let nextKey = 0;
const entryOf = (name, was) => ({ key: nextKey++, name, was });
const entriesOf = levels => levels.map(name => entryOf(name, name));

/**
 * Edits a provider's ordered levels; a renamed level keeps its exams through `was`, a removed one
 * moves its exams to Other.
 */
export default function LevelsEditor({ provider, onSaved }) {
  const [entries, setEntries] = useState(() => entriesOf(provider.levels ?? []));
  const isChanged = JSON.stringify(entries.map(entry => entry.name)) !== JSON.stringify(provider.levels ?? []);

  const change = (index, patch) => setEntries(current => replaceAt(current, index, { ...current[index], ...patch }));
  const save = useAction(async () => {
    await api.updateProviderLevels(
      provider.slug,
      entries.map(entry => ({ name: entry.name, was: entry.was })),
    );
    onSaved();
  });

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
            <MoveButtons
              index={index}
              count={entries.length}
              onMove={offset => setEntries(current => move(current, index, offset))}
              className="row-remove"
            />
            <RemoveButton label="Remove level" onClick={() => setEntries(current => removeAt(current, index))} />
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
          onClick={save.run}
          disabled={!isChanged || save.isBusy || entries.some(entry => !entry.name.trim())}
        >
          {save.isBusy ? 'Saving…' : 'Save levels'}
        </button>
        {save.error && (
          <span className="field-error" role="alert">
            {save.error.message}
          </span>
        )}
      </div>
    </div>
  );
}
