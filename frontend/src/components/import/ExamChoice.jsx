import { useMemo } from 'react';
import { NEW_PROVIDER } from '../../examChoice.js';
import Segmented from '../Segmented.jsx';

const AREA_EXAMPLE = 'Describe cloud concepts\nDescribe Azure architecture and services\nDescribe Azure management and governance';

/** The fields that say where an import's questions go: an existing exam, or a new exam with a listed or newly named provider. */
export default function ExamChoice({ value, onChange, exams, providers, areAreasRequired = false }) {
  const set = changes => onChange({ ...value, ...changes });
  const sorted = useMemo(() => [...(exams ?? [])].sort((a, b) => `${a.provider_name} ${a.code}`.localeCompare(`${b.provider_name} ${b.code}`)), [exams]);
  return (
    <>
      <Segmented label="Existing or new exam" options={[['existing', 'An existing exam'], ['new', 'A new exam']]} value={value.mode} onChange={mode => set({ mode })} />
      {value.mode === 'existing' && exams && (
        <label className="field">
          Exam
          <select value={value.exam} onChange={event => set({ exam: event.target.value })}>
            <option value="">Choose an exam…</option>
            {sorted.map(item => <option key={item.slug} value={item.slug}>{item.provider_name} · {item.code} · {item.title}</option>)}
          </select>
        </label>
      )}
      {value.mode === 'new' && providers && (
        <>
          <label className="field">
            Provider
            <select value={value.provider} onChange={event => set({ provider: event.target.value })}>
              <option value="">Choose a provider…</option>
              {providers.map(item => <option key={item.slug} value={item.slug}>{item.name}</option>)}
              <option value={NEW_PROVIDER}>Another provider (an admin checks it)…</option>
            </select>
          </label>
          {value.provider === NEW_PROVIDER && (
            <label className="field">
              Provider name
              <input value={value.providerName} onChange={event => set({ providerName: event.target.value })} maxLength={100} placeholder="Acme Cloud" />
            </label>
          )}
          <label className="field">
            Exam code
            <input value={value.code} onChange={event => set({ code: event.target.value })} maxLength={120} placeholder="DP-700" />
          </label>
          <label className="field">
            Exam title
            <input value={value.title} onChange={event => set({ title: event.target.value })} maxLength={255} />
          </label>
          <label className="field">
            {areAreasRequired ? 'Areas of the exam (one per line, required)' : 'Areas (one per line, optional)'}
            <textarea value={value.areasText} onChange={event => set({ areasText: event.target.value })} rows={5} placeholder={AREA_EXAMPLE} />
          </label>
          <p className="hint">
            The areas are the exam's skills measured, as the provider lists them on the exam's page or in its study guide (Microsoft: "Skills measured"). Every question of the PDF is sorted into one of them by the model, and you can change that in the review.
            Example, AZ-900: Describe cloud concepts · Describe Azure architecture and services · Describe Azure management and governance. A JSON file or ZIP brings its own areas.
          </p>
        </>
      )}
    </>
  );
}
