import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import ConfirmDeleteDialog from '../../domain/exam/ConfirmDeleteDialog.jsx';
import NewExamDialog from '../../domain/exam/NewExamDialog.jsx';
import NewProviderDialog from '../../domain/exam/NewProviderDialog.jsx';
import { mergeChange } from './catalogPending.js';
import ExamRow from './ExamRow.jsx';
import LevelsEditor from './LevelsEditor.jsx';
import Status from '../../shared/ui/Status.jsx';
import { formatNumber } from '../../shared/lib/format.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { searchExams } from '../../shared/lib/search.js';

export default function CatalogManager({ onChanged }) {
  const { refreshUser } = useAuth();
  const [search, setSearch] = useState('');
  const [dialog, setDialog] = useState(null);
  const [pending, setPending] = useState({});
  const [saveState, setSaveState] = useState({ isSaving: false, error: null });
  const providers = useFetch(api.providers, []);
  const exams = useFetch(api.allExams, []);
  const reload = () => {
    providers.reload();
    exams.reload();
    onChanged();
  };
  const closeAndReload = () => {
    setDialog(null);
    reload();
  };
  const pendingCount = Object.keys(pending).length;
  const examCount = slug => exams.data?.filter(exam => exam.provider === slug).length ?? 0;

  function changeExam(exam, patch) {
    setPending(current => mergeChange(current, exam, patch));
  }

  async function saveChanges() {
    setSaveState({ isSaving: true, error: null });
    try {
      for (const [slug, patch] of Object.entries(pending)) {
        await api.updateExam(slug, patch);
        setPending(({ [slug]: _, ...rest }) => rest);
      }
      setSaveState({ isSaving: false, error: null });
    } catch (saveError) {
      setSaveState({ isSaving: false, error: saveError.message });
    }
    reload();
  }

  const visibleExams = exams.data ? (search.trim() ? searchExams(exams.data, search) : exams.data) : [];
  const visibleProviders =
    providers.data?.filter(
      provider =>
        !search.trim() ||
        visibleExams.some(exam => exam.provider === provider.slug) ||
        provider.name.toLowerCase().includes(search.toLowerCase()),
    ) ?? [];

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">Providers &amp; exams</h2>
        <input
          className="search"
          type="search"
          placeholder="Search exams"
          value={search}
          onChange={event => setSearch(event.target.value)}
          aria-label="Search providers and exams"
        />
        <button type="button" className="button button-primary" onClick={() => setDialog({ kind: 'new-provider' })}>
          + Provider
        </button>
      </div>
      <Status
        isLoading={(providers.isLoading || exams.isLoading) && !exams.data}
        error={providers.error ?? exams.error}
      />
      {exams.data &&
        visibleProviders.map(provider => {
          const providerExams = visibleExams
            .filter(exam => exam.provider === provider.slug)
            .sort((first, second) => first.code.localeCompare(second.code));
          return (
            <details key={provider.slug} className="catalog-provider" open={Boolean(search.trim())}>
              <summary>
                <span className="catalog-provider-name">{provider.name}</span>
                <span className="hint">
                  {examCount(provider.slug)} exams · {formatNumber(provider.question_count)} questions
                </span>
                <span className="catalog-actions">
                  <button
                    type="button"
                    className="card-action"
                    onClick={() => setDialog({ kind: 'new-exam', provider })}
                  >
                    + Exam
                  </button>
                  <button
                    type="button"
                    className="card-action is-danger"
                    onClick={() => setDialog({ kind: 'delete-provider', provider })}
                  >
                    Delete
                  </button>
                </span>
              </summary>
              <LevelsEditor key={(provider.levels ?? []).join('|')} provider={provider} onSaved={reload} />
              {providerExams.length === 0 ? (
                <p className="hint">No exams yet.</p>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Exam</th>
                      <th className="number">Questions</th>
                      <th>Level</th>
                      <th>Status</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {providerExams.map(exam => (
                      <ExamRow
                        key={exam.slug}
                        exam={exam}
                        change={pending[exam.slug] ?? {}}
                        levels={provider.levels ?? []}
                        onChange={patch => changeExam(exam, patch)}
                        onDelete={() => setDialog({ kind: 'delete-exam', exam })}
                      />
                    ))}
                  </tbody>
                </table>
              )}
            </details>
          );
        })}
      {(pendingCount > 0 || saveState.error) && (
        <div className="catalog-savebar" role="status">
          <span>
            {saveState.error ? (
              <span className="field-error">{saveState.error}</span>
            ) : (
              `${pendingCount} unsaved ${pendingCount === 1 ? 'change' : 'changes'}`
            )}
          </span>
          <button
            type="button"
            className="button button-text"
            onClick={() => {
              setPending({});
              setSaveState({ isSaving: false, error: null });
            }}
            disabled={saveState.isSaving}
          >
            Discard
          </button>
          <button
            type="button"
            className="button button-primary"
            onClick={saveChanges}
            disabled={saveState.isSaving || pendingCount === 0}
          >
            {saveState.isSaving ? 'Saving…' : `Save changes (${pendingCount})`}
          </button>
        </div>
      )}
      {dialog?.kind === 'new-provider' && (
        <NewProviderDialog onClose={() => setDialog(null)} onCreated={closeAndReload} />
      )}
      {dialog?.kind === 'new-exam' && (
        <NewExamDialog provider={dialog.provider} onClose={() => setDialog(null)} onCreated={closeAndReload} />
      )}
      {dialog?.kind === 'delete-provider' && (
        <ConfirmDeleteDialog
          title={`Delete ${dialog.provider.name}?`}
          confirmText={dialog.provider.name}
          warning="It is hidden for everyone, with all its exams and their questions. Only continue if the provider should be gone."
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await api.deleteProvider(dialog.provider.slug);
            refreshUser();
            closeAndReload();
          }}
        >
          <p>
            This hides <strong>{dialog.provider.name}</strong> with its {examCount(dialog.provider.slug)} exams and{' '}
            {formatNumber(dialog.provider.question_count)} questions.
          </p>
        </ConfirmDeleteDialog>
      )}
      {dialog?.kind === 'delete-exam' && (
        <ConfirmDeleteDialog
          title={`Delete ${dialog.exam.code}?`}
          confirmText={dialog.exam.code}
          warning="It is hidden for everyone, with all its questions, case studies, flags and PDFs. Only continue if the exam should be gone."
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await api.deleteExam(dialog.exam.slug);
            refreshUser();
            closeAndReload();
          }}
        >
          <p>
            This hides <strong>{dialog.exam.title}</strong> with all {formatNumber(dialog.exam.question_count)}{' '}
            questions, its areas, case studies and scenarios.
          </p>
        </ConfirmDeleteDialog>
      )}
    </section>
  );
}
