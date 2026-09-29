import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import Dialog from './Dialog.jsx';
import { describeTime, exportBody, STATE_LABELS } from '../exportOptions.js';
import { pause, pollUntil } from '../polling.js';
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

const PLACEMENTS = [['appendix', 'In appendix'], ['inline', 'With each question']];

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

function startDownload(url) {
  const link = document.createElement('a');
  link.href = url;
  link.click();
}

function ReadyExports({ exam }) {
  const [version, setVersion] = useState(0);
  const list = useFetch(() => api.exportList(exam.slug), [exam.slug, version]);
  const variants = list.data?.variants ?? [];
  const isBuilding = variants.some(variant => variant.state === 'building');

  useEffect(() => {
    if (!isBuilding) return undefined;
    const timer = setTimeout(() => setVersion(current => current + 1), 5000);
    return () => clearTimeout(timer);
  }, [isBuilding, version]);

  async function build(options) {
    await api.requestExport(exam.slug, options);
    setVersion(current => current + 1);
  }

  async function rebuildAll() {
    await api.rebuildExports(exam.slug);
    setVersion(current => current + 1);
  }

  if (!list.data) return <p className="hint">Checking the ready-made PDFs…</p>;
  return (
    <fieldset className="export-group">
      <legend>Ready-made PDFs</legend>
      <ul className="export-ready">
        {variants.map(variant => (
          <li key={variant.id}>
            <span className="export-ready-label">{variant.label}</span>
            <span className={`chip chip-${variant.state === 'ready' ? 'success' : variant.state === 'failed' ? 'danger' : 'muted'}`}>{STATE_LABELS[variant.state]}</span>
            <span className="export-ready-when">{describeTime(variant.generated_at)}</span>
            {variant.url && <a className="button button-text" href={variant.url}>Download</a>}
            {!variant.url && variant.state !== 'building' && <button type="button" className="button button-text" onClick={() => build(variant.options)}>Build now</button>}
          </li>
        ))}
      </ul>
      <p className="hint">Rebuilt every night when an exam changed.{list.data.can_refresh && <> <button type="button" className="link-button" onClick={rebuildAll}>Rebuild now</button></>}</p>
    </fieldset>
  );
}

export default function ExportDialog({ exam, initial = {}, onClose }) {
  const { preferences } = useAuth().user;
  const [options, setOptions] = useState({ ...exportDefaults(preferences), ...initial });
  const [request, setRequest] = useState({ phase: 'idle', error: null });
  const isClosed = useRef(false);
  const update = patch => setOptions(current => ({ ...current, ...patch }));
  const filterKey = JSON.stringify([options.area, options.context, options.type, options.unverified]);
  const count = useFetch(
    () => api.questions(exam.slug, 1, 1, { area: options.area, context: options.context, type: options.type }, !options.unverified),
    [exam.slug, filterKey],
  );
  const questionCount = count.data?.count;

  useEffect(() => {
    isClosed.current = false;
    return () => { isClosed.current = true; };
  }, []);

  async function handleExport() {
    setRequest({ phase: 'building', error: null });
    try {
      const first = await api.requestExport(exam.slug, exportBody(options));
      const finished = first.state === 'ready' ? first : await pollUntil(async () => {
        const status = await api.exportStatus(exam.slug, first.key);
        return status.state === 'ready' || status.state === 'failed' ? status : null;
      }, { sleep: pause, isCancelled: () => isClosed.current });
      if (isClosed.current) return;
      if (!finished || finished.state === 'failed') throw new Error(finished?.error || 'The PDF could not be built. Try again later.');
      startDownload(finished.url);
      setRequest({ phase: 'done', error: null });
    } catch (exportError) {
      setRequest({ phase: 'idle', error: exportError.message });
    }
  }

  const areas = exam.areas.map(area => ({ value: String(area.id), label: area.name || 'No area', count: area.count }));
  const contexts = exam.contexts.filter(context => context.count > 0).map(context => ({ value: context.kind, label: CONTEXT_LABELS[context.kind], count: context.count }));
  const types = Object.entries(exam.type_counts).map(([type, typeCount]) => ({ value: type, label: TYPE_LABELS[type], count: typeCount }));

  return (
    <Dialog title={`Export ${exam.code} as PDF`} onClose={onClose}>
      <div className="dialog-body">
        <ReadyExports exam={exam} />
        <h3 className="export-custom-title">Custom PDF</h3>
        <p className="hint">Other combinations are built on request, usually within a minute or two, and kept for the next time.</p>
        <div className="export-toggles">
          <Toggle checked={options.solutions} onChange={solutions => update({ solutions })}>Include solutions</Toggle>
          <Toggle checked={options.explanations} onChange={explanations => update({ explanations })} disabled={!options.solutions}>…with explanations</Toggle>
          <Toggle checked={options.unverified} onChange={unverified => update({ unverified })}>Include unverified questions</Toggle>
        </div>
        <div className="export-choices">
          <Choice title="Order" name="export-order" value={options.order} onChange={order => update({ order })} choices={[['area', 'By area'], ['random', 'Random']]} />
          {exam.contexts.some(context => context.kind === 'case_study' && context.count > 0) && (
            <Choice title="Case studies" name="export-case-studies" value={options.caseStudies} onChange={caseStudies => update({ caseStudies })} choices={PLACEMENTS} />
          )}
          {exam.contexts.some(context => context.kind === 'scenario' && context.count > 0) && (
            <Choice title="Scenarios" name="export-scenarios" value={options.scenarios} onChange={scenarios => update({ scenarios })} choices={PLACEMENTS} />
          )}
        </div>
        <div className="export-filters">
          {areas.length > 1 && <CheckboxGroup title="Areas" options={areas} selected={options.area} onChange={area => update({ area })} />}
          {contexts.length > 1 && <CheckboxGroup title="Kind" options={contexts} selected={options.context} onChange={context => update({ context })} />}
          {types.length > 1 && <CheckboxGroup title="Question type" options={types} selected={options.type} onChange={type => update({ type })} />}
        </div>
      </div>
      <footer className="dialog-footer">
        <span className="export-count" role="status">
          {request.phase === 'building' ? 'Building your PDF… this usually takes one to two minutes. It downloads when it is ready.'
            : request.error ? <span className="field-error">{request.error}</span>
              : request.phase === 'done' ? 'Downloaded.'
                : questionCount === undefined ? 'Counting…' : `${questionCount} question${questionCount === 1 ? '' : 's'} will be exported`}
        </span>
        <button type="button" className="button button-text" onClick={onClose}>Close</button>
        <button type="button" className="button button-primary" onClick={handleExport} disabled={request.phase === 'building' || !questionCount}>
          {request.phase === 'building' ? 'Building…' : 'Get PDF'}
        </button>
      </footer>
    </Dialog>
  );
}
