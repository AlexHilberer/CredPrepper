export const NEW_PROVIDER = '__new__';

export const emptyChoice = () => ({ mode: 'existing', exam: '', provider: '', providerName: '', code: '', title: '', areasText: '' });

/** The areas a person typed, one per line, without blanks. */
export const areaLines = text => text.split('\n').map(line => line.trim()).filter(Boolean);

/** The form state that describes where an import's questions currently go. */
export function choiceFromJob(job) {
  if (job.exam) return { ...emptyChoice(), mode: 'existing', exam: job.exam };
  const proposed = job.new_exam ?? {};
  return {
    ...emptyChoice(),
    mode: 'new',
    provider: proposed.provider ?? (proposed.provider_name ? NEW_PROVIDER : ''),
    providerName: proposed.provider_name ?? '',
    code: proposed.code ?? '',
    title: proposed.title ?? '',
    areasText: (proposed.areas_given ?? []).join('\n'),
  };
}

export function isChoiceReady(choice, areNeededAreas = false) {
  if (choice.mode === 'existing') return Boolean(choice.exam);
  const hasProvider = choice.provider === NEW_PROVIDER ? Boolean(choice.providerName.trim()) : Boolean(choice.provider);
  return hasProvider && Boolean(choice.code.trim()) && Boolean(choice.title.trim()) && (!areNeededAreas || areaLines(choice.areasText).length > 0);
}

/** The request body for starting an import or changing its exam. */
export function choiceBody(choice) {
  if (choice.mode === 'existing') return { exam: choice.exam };
  const provider = choice.provider === NEW_PROVIDER ? { provider_name: choice.providerName.trim() } : { provider: choice.provider };
  const areas = areaLines(choice.areasText);
  return { new_exam: { ...provider, code: choice.code.trim(), title: choice.title.trim(), ...(areas.length ? { areas } : {}) } };
}

/** Whether saving this choice points the import at another exam, which means checking its questions again. */
export const changesTarget = (choice, job) => (choice.mode === 'existing' ? choice.exam !== job.exam : Boolean(job.exam));
