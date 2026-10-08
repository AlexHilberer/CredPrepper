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
  const [choice, setChoice] = useState({ solutions: false, explanations: true, unverified: false, caseStudies: 'appendix', scenarios: 'inline' });
  const [error, setError] = useState(null);
  const [version, setVersion] = useState(0);
  const list = useFetch(() => api.exportList(exam.slug, { unverified: choice.unverified }), [exam.slug, choice.unverified, version]);
  const variants = list.data?.variants ?? [];
  const hasCaseStudies = variants.some(variant => variant.case_studies);
  const hasScenarios = variants.some(variant => variant.scenarios);
  const selected = findVariant(variants, choice);
  const isBuilding = variants.some(variant => variant.state === 'building');
  const update = patch => setChoice(current => ({ ...current, ...patch }));

  async function build() {
    setError(null);
    try {
      await api.buildExport(exam.slug, selected.key);
      setVersion(current => current + 1);
    } catch (buildError) {
      setError(buildError.message);
    }
  }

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
          <Toggle checked={choice.unverified} onChange={unverified => update({ unverified })}>Include unverified questions</Toggle>
        </div>
        {choice.unverified && <p className="note">PDFs with unverified questions are not built ahead of time. They are built when you ask, which can take a while (usually a few minutes), and are kept for the next time. You can close this window; the PDF will be here when it is ready.</p>}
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
          {error ? <span className="field-error">{error}</span>
            : !list.data ? 'Checking the PDFs…' : !selected ? 'This combination is not offered.'
              : selected.state === 'building' ? 'Building this PDF… this can take a while. You can close this window.'
                : selected.url ? <><span className={`chip chip-${CHIP[selected.state] ?? 'muted'}`}>{STATE_LABELS[selected.state]}</span> {describeTime(selected.generated_at)}</>
                  : choice.unverified ? 'This PDF has not been built yet.' : 'This PDF has not been built yet. Ask an admin to build it.'}
        </span>
        <button type="button" className="button button-text" onClick={onClose}>Close</button>
        {selected?.url && <a className="button button-primary" href={selected.url}>Download PDF</a>}
        {selected && choice.unverified && selected.state !== 'building' && (
          <button type="button" className={`button ${selected.url ? 'button-text' : 'button-primary'}`} onClick={build}>{selected.url ? 'Rebuild' : 'Build this PDF'}</button>
        )}
        {!selected?.url && !(selected && choice.unverified && selected.state !== 'building') && <button type="button" className="button button-primary" disabled>{selected?.state === 'building' ? 'Building…' : 'Download PDF'}</button>}
      </footer>
    </Dialog>
  );
}
