import { useMemo } from 'react';
import SearchSelect from '../../shared/ui/SearchSelect.jsx';

/** A searchable single choice over exams (`exams`: slug, code, title, provider_name); the chosen slug goes to `onChange`; `counts` (slug to number) adds a count to each option. */
export default function ExamPicker({ exams, exam, onChange, emptyLabel = 'Choose an exam…', counts }) {
  const options = useMemo(
    () =>
      exams.map(item => ({
        value: item.slug,
        label: `${item.code} · ${item.title}`,
        keywords: item.provider_name,
        count: counts ? (counts[item.slug] ?? 0) : undefined,
      })),
    [exams, counts],
  );
  return (
    <SearchSelect label="Exam" options={options} value={exam} onChange={onChange} allLabel={emptyLabel} searchable />
  );
}
