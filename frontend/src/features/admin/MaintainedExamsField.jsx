import { useMemo } from 'react';
import SearchSelect from '../../shared/ui/SearchSelect.jsx';

const MAX_CODE_LENGTH = 12;

// Some providers use long slugs as codes that repeat the title.
const labelOf = exam => (exam.code.length <= MAX_CODE_LENGTH ? `${exam.code} · ${exam.title}` : exam.title);

export default function MaintainedExamsField({ exams, selected, onChange, label }) {
  const options = useMemo(
    () =>
      exams
        .map(exam => ({ value: exam.slug, label: labelOf(exam), group: exam.provider_name, keywords: exam.code }))
        .sort((a, b) => a.group.localeCompare(b.group)),
    [exams],
  );
  return (
    <SearchSelect
      label={label}
      showLabel={false}
      options={options}
      value={selected}
      onChange={onChange}
      emptyMeansAll={false}
      placeholder="No exams selected"
      multiple
      searchable
    />
  );
}
