import { useState } from 'react';

export default function AreaPicker({ question, areas, onSet, isBusy = false }) {
  const [areaId, setAreaId] = useState('');
  return (
    <span className="area-picker">
      <select
        value={areaId}
        onChange={event => setAreaId(event.target.value)}
        aria-label={`Area for question ${question.number}`}
      >
        <option value="">Choose an area…</option>
        {areas.map(area => (
          <option key={area.id} value={area.id}>
            {area.name}
          </option>
        ))}
      </select>
      <button
        type="button"
        className="button button-primary"
        disabled={!areaId || isBusy}
        onClick={() => onSet(question, Number(areaId))}
      >
        Set area
      </button>
    </span>
  );
}
