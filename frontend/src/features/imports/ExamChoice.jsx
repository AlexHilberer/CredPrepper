import { useMemo, useState } from 'react';
import { NEW_PROVIDER } from './examChoice.js';
import { searchExams } from '../../shared/lib/search.js';
import { Field } from '../../shared/ui/FormBits.jsx';
import Segmented from '../../shared/ui/Segmented.jsx';
import AreaList from './AreaList.jsx';

export const AREAS_HINT =
  'An area is one of the skills an exam measures, as the provider lists them in the exam ' +
  'outline (Microsoft: "Skills measured", for example "Design identity, governance, and ' +
  'monitoring solutions"). Leave out the percentages. Every question belongs to one area, so ' +
  'people can practise one skill at a time.';

/**
 * Existing or new exam, and the fields that go with it: an exam to pick, or a provider (listed or
 * newly named), a code and a title.
 */
export function ExamFields({ value, onChange, exams, providers }) {
  const set = changes => onChange({ ...value, ...changes });
  const [search, setSearch] = useState('');
  const sorted = useMemo(
    () =>
      [...(exams ?? [])].sort((a, b) => `${a.provider_name} ${a.code}`.localeCompare(`${b.provider_name} ${b.code}`)),
    [exams],
  );
  const shown = search.trim() ? searchExams(sorted, search).filter(item => item.slug !== value.exam) : sorted;
  const chosen = sorted.find(item => item.slug === value.exam);
  return (
    <div className="exam-fields">
      <Segmented
        label="Existing or new exam"
        options={[
          ['existing', 'An existing exam'],
          ['new', 'A new exam'],
        ]}
        value={value.mode}
        onChange={mode => set({ mode })}
      />
      {value.mode === 'existing' && exams && (
        <>
          <Field label="Search exams" hint="Type words of the exam code, title or provider.">
            {control => (
              <input
                {...control}
                className="editor-input"
                type="search"
                value={search}
                onChange={event => setSearch(event.target.value)}
                placeholder="For example fabric data engineer"
              />
            )}
          </Field>
          <Field label="Exam">
            {control => (
              <select {...control} value={value.exam} onChange={event => set({ exam: event.target.value })}>
                <option value="">
                  {search.trim() && shown.length === 0 && !chosen ? 'No exam matches' : 'Choose an exam…'}
                </option>
                {[...(chosen ? [chosen] : []), ...shown].map(item => (
                  <option key={item.slug} value={item.slug}>
                    {item.provider_name} · {item.code} · {item.title}
                  </option>
                ))}
              </select>
            )}
          </Field>
        </>
      )}
      {value.mode === 'new' && providers && (
        <div className="form-grid">
          <Field label="Provider">
            {control => (
              <select {...control} value={value.provider} onChange={event => set({ provider: event.target.value })}>
                <option value="">Choose a provider…</option>
                {providers.map(item => (
                  <option key={item.slug} value={item.slug}>
                    {item.name}
                  </option>
                ))}
                <option value={NEW_PROVIDER}>Another provider (an admin checks it)…</option>
              </select>
            )}
          </Field>
          {value.provider === NEW_PROVIDER && (
            <Field label="Provider name">
              {control => (
                <input
                  {...control}
                  className="editor-input"
                  value={value.providerName}
                  onChange={event => set({ providerName: event.target.value })}
                  maxLength={100}
                  placeholder="Acme Cloud"
                />
              )}
            </Field>
          )}
          <Field label="Exam code">
            {control => (
              <input
                {...control}
                className="editor-input"
                value={value.code}
                onChange={event => set({ code: event.target.value })}
                maxLength={120}
                placeholder="DP-700"
              />
            )}
          </Field>
          <Field label="Exam title">
            {control => (
              <input
                {...control}
                className="editor-input"
                value={value.title}
                onChange={event => set({ title: event.target.value })}
                maxLength={255}
                placeholder="Implementing Data Engineering Solutions Using Microsoft Fabric"
              />
            )}
          </Field>
        </div>
      )}
    </div>
  );
}

/** The areas of a new exam as an editable list. */
export function AreasField({ value, onChange, isRequired }) {
  return <AreaList value={value.areas} onChange={areas => onChange({ ...value, areas })} isRequired={isRequired} />;
}

/** Both together, for the dialog that changes an import's exam. */
export default function ExamChoice({ value, onChange, exams, providers, areAreasRequired = false }) {
  return (
    <div className="exam-choice">
      <ExamFields value={value} onChange={onChange} exams={exams} providers={providers} />
      {value.mode === 'new' && providers && (
        <Field
          label={areAreasRequired ? 'Areas of the exam (required)' : 'Areas of the exam (optional)'}
          hint={AREAS_HINT}
        >
          <AreasField value={value} onChange={onChange} isRequired={areAreasRequired} />
        </Field>
      )}
    </div>
  );
}
