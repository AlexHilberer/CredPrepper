import { useState } from 'react';
import { api } from '../../api.js';
import Dialog from '../../components/Dialog.jsx';
import QuestionCard from '../../components/QuestionCard.jsx';
import ConfirmDeleteDialog from '../../components/admin/ConfirmDeleteDialog.jsx';
import Status from '../../components/Status.jsx';
import { describeTime } from '../../exportOptions.js';
import useFetch from '../../hooks/useFetch.js';
import { TYPE_LABELS } from '../../questionTypes.js';
import { preview } from '../../textPreview.js';

export default function DeletedItems({ onChanged }) {
  const [version, setVersion] = useState(0);
  const [dialog, setDialog] = useState(null);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);
  const [viewing, setViewing] = useState(null);
  const deleted = useFetch(api.deletedItems, [version]);
  const data = deleted.data;
  const isEmpty = data && !data.questions.length && !data.exams.length && !data.providers.length;

  async function run(action, kind, id, text) {
    setError(null);
    try {
      await (action === 'restore' ? api.restoreDeleted(kind, id) : api.purgeDeleted(kind, id));
      setMessage(text);
      setVersion(current => current + 1);
      onChanged();
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function view(question) {
    setError(null);
    try {
      setViewing({ ...question, full: await api.deletedQuestion(question.id) });
    } catch (failure) {
      setError(failure.message);
    }
  }

  function purgeQuestion(question) {
    if (window.confirm(`Delete question ${question.number} of ${question.exam_code} for good? Its progress entries and uploaded images go too. This cannot be undone.`)) {
      run('purge', 'question', question.id, `Question ${question.number} of ${question.exam_code} deleted for good.`);
    }
  }

  return (
    <section className="exam-panel admin-card">
      <h2 className="panel-title">Deleted items</h2>
      <p className="hint">Deleted questions, exams and providers are hidden from everyone. Restore them here, or delete them for good, which also removes everything that points at them.</p>
      {message && <p className="notice" role="status">{message}</p>}
      {error && <p className="field-error" role="alert">{error}</p>}
      <Status isLoading={deleted.isLoading && !data} error={deleted.error} />
      {isEmpty && <p className="message">Nothing is deleted.</p>}
      {data?.providers.length > 0 && (
        <>
          <h3>Providers</h3>
          <table className="data-table">
            <tbody>
              {data.providers.map(provider => (
                <tr key={provider.slug}>
                  <td><strong>{provider.name}</strong> <span className="hint">{provider.exam_count} exams · deleted {describeTime(provider.deleted_at)}</span></td>
                  <td className="catalog-actions">
                    <button type="button" className="card-action" onClick={() => run('restore', 'provider', provider.slug, `${provider.name} restored with its exams.`)}>Restore</button>
                    <button type="button" className="card-action is-danger" onClick={() => setDialog({ kind: 'provider', id: provider.slug, name: provider.name, text: `${provider.name} and its ${provider.exam_count} exams` })}>Delete for good</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {data?.exams.length > 0 && (
        <>
          <h3>Exams</h3>
          <table className="data-table">
            <tbody>
              {data.exams.map(exam => (
                <tr key={exam.slug}>
                  <td><span className="exam-code">{exam.code}</span> {exam.title} <span className="hint">{exam.question_count} questions · deleted {describeTime(exam.deleted_at)}</span></td>
                  <td className="catalog-actions">
                    <button type="button" className="card-action" onClick={() => run('restore', 'exam', exam.slug, `${exam.code} restored.`)}>Restore</button>
                    <button type="button" className="card-action is-danger" onClick={() => setDialog({ kind: 'exam', id: exam.slug, name: exam.code, text: `${exam.title} with all its questions` })}>Delete for good</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {data?.questions.length > 0 && (
        <>
          <h3>Questions</h3>
          <table className="data-table">
            <tbody>
              {data.questions.map(question => (
                <tr key={question.id}>
                  <td>
                    <span className="exam-code">{question.exam_code}</span> #{question.number} <span className="hint">· {TYPE_LABELS[question.type]} · deleted {describeTime(question.deleted_at)}{question.deleted_by ? ` by ${question.deleted_by}` : ''}</span>
                    <div className="problem-preview">{preview(question.stem)}</div>
                  </td>
                  <td className="catalog-actions">
                    <button type="button" className="card-action" onClick={() => view(question)}>View</button>
                    <button type="button" className="card-action" onClick={() => run('restore', 'question', question.id, `Question ${question.number} of ${question.exam_code} restored.`)}>Restore</button>
                    <button type="button" className="card-action is-danger" onClick={() => purgeQuestion(question)}>Delete for good</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {viewing && (
        <Dialog title={`${viewing.exam_code} #${viewing.number} (deleted)`} onClose={() => setViewing(null)}>
          <div className="dialog-body">
            <QuestionCard question={{ ...viewing.full, can_edit: false, can_delete: false }} isRevealedByDefault />
          </div>
          <div className="dialog-footer">
            <button type="button" className="card-action" onClick={() => { const { id, number, exam_code: code } = viewing; setViewing(null); run('restore', 'question', id, `Question ${number} of ${code} restored.`); }}>Restore</button>
            <button type="button" className="card-action" onClick={() => setViewing(null)}>Close</button>
          </div>
        </Dialog>
      )}
      {dialog && (
        <ConfirmDeleteDialog
          title={`Delete ${dialog.name} for good?`} confirmText={dialog.name} actionLabel="Delete for good"
          warning="This removes the questions, panels, PDFs, progress, exam history, images and maintainer assignments that belong to it. It cannot be undone."
          onClose={() => setDialog(null)}
          onConfirm={async () => { await api.purgeDeleted(dialog.kind, dialog.id); setDialog(null); setMessage(`${dialog.name} deleted for good.`); setVersion(current => current + 1); onChanged(); }}
        >
          <p>This permanently deletes <strong>{dialog.text}</strong>.</p>
        </ConfirmDeleteDialog>
      )}
    </section>
  );
}
