import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { exportUrl, filenameFrom } from '../exportOptions.js';
import { exportDefaults } from '../preferences.js';
import { isSelected, toggleOption } from '../filters.js';
import useFetch from '../hooks/useFetch.js';
import { CONTEXT_LABELS, TYPE_LABELS } from '../questionTypes.js';

function CheckboxGroup({ title, options, selected, onChange }) {
  const allValues = options.map(option => option.value);
  return (
    <fieldset className="export-group">
      <legend>{title}</legend>
      {options.map(option => (
        <label key={option.value} className="filter-option">
          <input type="checkbox" checked={isSelected(selected, option.value)} onChange={() => onChange(toggleOption(selected, option.value, allValues))} />
          <span className="filter-label">{option.label}</span>
          <span className="filter-count">{option.count}</span>
        </label>
      ))}
    </fieldset>
  );
}

const PLACEMENTS = [['appendix', 'in appendix'], ['inline', 'with each question']];

function Choice({ title, name, value, onChange, choices }) {
  return (
    <fieldset className="export-group">
      <legend>{title}</legend>
      <div className="segmented" role="radiogroup" aria-label={title}>
        {choices.map(([choice, label]) => (
          <label key={choice} className={value === choice ? 'is-active' : ''}>
            <input type="radio" name={name} checked={value === choice} onChange={() => onChange(choice)} />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Toggle({ checked, onChange, children, disabled = false }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={checked} onChange={event => onChange(event.target.checked)} disabled={disabled} />
      <span className="switch-track" aria-hidden="true" />
      {children}
    </label>
  );
}

async function download(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const detail = response.headers.get('Content-Type')?.includes('json') ? (await response.json()).detail : null;
    throw new Error(typeof detail === 'string' ? detail : `Export failed (${response.status}).`);
  }
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await response.blob());
  link.download = filenameFrom(response.headers.get('Content-Disposition'), 'questions.pdf');
  link.click();
  URL.revokeObjectURL(link.href);
}

export default function ExportDialog({ exam, providerSlug, initial = {}, onClose }) {
  const { preferences } = useAuth().user;
  const [options, setOptions] = useState({ ...exportDefaults(preferences), ...initial });
  const [state, setState] = useState({ isExporting: false, error: null, isDone: false });
  const update = patch => setOptions(current => ({ ...current, ...patch }));
  const filterKey = JSON.stringify([options.area, options.context, options.type, options.unverified]);
  const count = useFetch(
    () => api.questions(exam.slug, 1, 1, { area: options.area, context: options.context, type: options.type }, !options.unverified),
    [exam.slug, filterKey],
  );
  const questionCount = count.data?.count;

  useEffect(() => {
    const closeOnEscape = event => event.key === 'Escape' && !state.isExporting && onClose();
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [onClose, state.isExporting]);

  async function handleExport() {
    setState({ isExporting: true, error: null, isDone: false });
    try {
      const seed = options.order === 'random' ? Math.floor(Math.random() * 1_000_000) + 1 : undefined;
      await download(exportUrl(providerSlug, exam.slug, { ...options, seed }));
      setState({ isExporting: false, error: null, isDone: true });
    } catch (exportError) {
      setState({ isExporting: false, error: exportError.message, isDone: false });
    }
  }

  const areas = exam.areas.map(area => ({ value: String(area.id), label: area.name || 'No area', count: area.count }));
  const contexts = exam.contexts.filter(context => context.count > 0).map(context => ({ value: context.kind, label: CONTEXT_LABELS[context.kind], count: context.count }));
  const types = Object.entries(exam.type_counts).map(([type, typeCount]) => ({ value: type, label: TYPE_LABELS[type], count: typeCount }));

  return (
    <div className="dialog-backdrop" onMouseDown={event => event.target === event.currentTarget && !state.isExporting && onClose()}>
      <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="export-title">
        <header className="dialog-header">
          <h2 id="export-title" className="panel-title">export {exam.code} as pdf</h2>
          <button type="button" className="row-remove" onClick={onClose} disabled={state.isExporting} aria-label="Close">×</button>
        </header>
        <div className="dialog-body">
          <div className="export-toggles">
            <Toggle checked={options.solutions} onChange={solutions => update({ solutions })}>Include solutions</Toggle>
            <Toggle checked={options.explanations} onChange={explanations => update({ explanations })} disabled={!options.solutions}>…with explanations</Toggle>
            <Toggle checked={options.unverified} onChange={unverified => update({ unverified })}>Include unverified questions</Toggle>
          </div>
          <div className="export-choices">
            <Choice title="order" name="export-order" value={options.order} onChange={order => update({ order })} choices={[['area', 'by area'], ['random', 'random']]} />
            {exam.contexts.some(context => context.kind === 'case_study' && context.count > 0) && (
              <Choice title="case studies" name="export-case-studies" value={options.caseStudies} onChange={caseStudies => update({ caseStudies })} choices={PLACEMENTS} />
            )}
            {exam.contexts.some(context => context.kind === 'scenario' && context.count > 0) && (
              <Choice title="scenarios" name="export-scenarios" value={options.scenarios} onChange={scenarios => update({ scenarios })} choices={PLACEMENTS} />
            )}
          </div>
          <div className="export-filters">
            {areas.length > 1 && <CheckboxGroup title="areas" options={areas} selected={options.area} onChange={area => update({ area })} />}
            {contexts.length > 1 && <CheckboxGroup title="kind" options={contexts} selected={options.context} onChange={context => update({ context })} />}
            {types.length > 1 && <CheckboxGroup title="question type" options={types} selected={options.type} onChange={type => update({ type })} />}
          </div>
        </div>
        <footer className="dialog-footer">
          <span className="export-count" role="status">
            {state.isExporting ? 'typesetting… large exams take one to two minutes'
              : state.error ? <span className="field-error">{state.error}</span>
                : state.isDone ? 'Downloaded.'
                  : questionCount === undefined ? 'counting…' : `${questionCount} question${questionCount === 1 ? '' : 's'} will be exported`}
          </span>
          <button type="button" className="button button-text" onClick={onClose} disabled={state.isExporting}>cancel</button>
          <button type="button" className="button button-primary" onClick={handleExport} disabled={state.isExporting || !questionCount}>
            {state.isExporting ? 'exporting…' : 'export pdf'}
          </button>
        </footer>
      </section>
    </div>
  );
}
