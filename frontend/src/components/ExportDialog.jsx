import { useEffect, useState } from 'react';
import { api } from '../api.js';
import Dialog from './Dialog.jsx';
import { describeTime, findVariant, STATE_LABELS } from '../exportOptions.js';
import useFetch from '../hooks/useFetch.js';

const POLL_MS = 5000;
const PLACEMENTS = [['appendix', 'In appendix'], ['inline', 'With each question']];
const CHIP = { ready: 'success', failed: 'danger', outdated: 'primary' };

function Toggle({ checked, onChange, children, disabled = false }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={checked} onChange={event => onChange(event.target.checked)} disabled={disabled} />
      <span className="switch-track" aria-hidden="true" />
      {children}
    </label>
  );
}

function Placement({ title, name, value, onChange }) {
  return (
    <fieldset className="export-group">
      <legend>{title}</legend>
      <div className="segmented" role="radiogroup" aria-label={title}>
        {PLACEMENTS.map(([choice, label]) => (
          <label key={choice} className={value === choice ? 'is-active' : ''}>
            <input type="radio" name={name} checked={value === choice} onChange={() => onChange(choice)} />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export default function ExportDialog({ exam, onClose }) {
  const [choice, setChoice] = useState({ solutions: false, explanations: true, caseStudies: 'appendix', scenarios: 'inline' });
  const [version, setVersion] = useState(0);
  const list = useFetch(() => api.exportList(exam.slug), [exam.slug, version]);
  const variants = list.data?.variants ?? [];
  const hasCaseStudies = variants.some(variant => variant.case_studies);
  const hasScenarios = variants.some(variant => variant.scenarios);
  const selected = findVariant(variants, choice);
  const isBuilding = variants.some(variant => variant.state === 'building');
  const update = patch => setChoice(current => ({ ...current, ...patch }));

  useEffect(() => {
    if (!isBuilding) return undefined;
    const timer = setTimeout(() => setVersion(current => current + 1), POLL_MS);
    return () => clearTimeout(timer);
  }, [isBuilding, version]);

  return (
    <Dialog title={`Download ${exam.code} as PDF`} onClose={onClose}>
      <div className="dialog-body">
        <div className="export-toggles">
          <Toggle checked={choice.solutions} onChange={solutions => update({ solutions })}>Include solutions</Toggle>
          <Toggle checked={choice.explanations && choice.solutions} onChange={explanations => update({ explanations })} disabled={!choice.solutions}>…with explanations</Toggle>
        </div>
        {(hasCaseStudies || hasScenarios) && (
          <div className="export-choices">
            {hasCaseStudies && <Placement title="Case studies" name="export-case-studies" value={choice.caseStudies} onChange={caseStudies => update({ caseStudies })} />}
            {hasScenarios && <Placement title="Scenarios" name="export-scenarios" value={choice.scenarios} onChange={scenarios => update({ scenarios })} />}
          </div>
        )}
        <p className="hint">PDFs are built ahead of time and refreshed every Sunday. An outdated PDF is still correct for the questions it was built from.</p>
      </div>
      <footer className="dialog-footer">
        <span className="export-count" role="status">
          {!list.data ? 'Checking the PDFs…' : !selected ? 'This combination is not offered.' : selected.url
            ? <><span className={`chip chip-${CHIP[selected.state] ?? 'muted'}`}>{STATE_LABELS[selected.state]}</span> {describeTime(selected.generated_at)}</>
            : 'This PDF has not been built yet. Ask an admin to build it.'}
        </span>
        <button type="button" className="button button-text" onClick={onClose}>Close</button>
        {selected?.url
          ? <a className="button button-primary" href={selected.url}>Download PDF</a>
          : <button type="button" className="button button-primary" disabled>Download PDF</button>}
      </footer>
    </Dialog>
  );
}
