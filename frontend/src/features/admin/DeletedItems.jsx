import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import QuestionPreviewDialog from '../../domain/question/QuestionPreviewDialog.jsx';
import ConfirmDeleteDialog from '../../domain/exam/ConfirmDeleteDialog.jsx';
import Status from '../../shared/ui/Status.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { TYPE_LABELS } from '../../domain/question/questionTypes.js';
import { preview } from '../../shared/lib/textPreview.js';
import Icon from '../../shared/ui/Icon.jsx';

export default function DeletedItems({ onChanged }) {
  const { refreshUser } = useAuth();
  const [dialog, setDialog] = useState(null);
  const [message, setMessage] = useState(null);
  const [viewing, setViewing] = useState(null);
  const deleted = useFetch(api.deletedItems, []);
  const data = deleted.data;
  const isEmpty = data && !data.questions.length && !data.exams.length && !data.providers.length;

  const action = useAction();
  const run = (kind, id, text) =>
    action.run(async () => {
      await api.restoreDeleted(kind, id);
      setMessage(text);
      deleted.reload();
      onChanged();
      refreshUser();
    });
  const view = question =>
    action.run(async () => setViewing({ ...question, full: await api.deletedQuestion(question.id) }));

  return (
    <section className="exam-panel admin-card">
      <h2 className="panel-title">Deleted items</h2>
      <p className="hint">
        Deleted questions, exams and providers are hidden from everyone. Restore them here, or delete them for good,
        which also removes everything that points at them.
      </p>
      {message && (
        <p className="notice" role="status">
          {message}
        </p>
      )}
      <ErrorNote error={action.error} />
      <Status fetch={deleted} />
      {isEmpty && <p className="message">Nothing is deleted.</p>}
      {data?.providers.length > 0 && (
        <>
          <h3>Providers</h3>
          <table className="data-table">
            <tbody>
              {data.providers.map(provider => (
                <tr key={provider.slug}>
                  <td>
                    <strong>{provider.name}</strong>{' '}
                    <span className="hint">
                      {provider.exam_count} exams · deleted {formatDateTime(provider.deleted_at)}
                    </span>
                  </td>
                  <td className="catalog-actions">
                    <button
                      type="button"
                      className="card-action"
                      onClick={() => run('provider', provider.slug, `${provider.name} restored with its exams.`)}
                    >
                      <Icon name="undo" />
                      Restore
                    </button>
                    <button
                      type="button"
                      className="card-action is-danger"
                      onClick={() =>
                        setDialog({
                          kind: 'provider',
                          id: provider.slug,
                          name: provider.name,
                          text: `${provider.name} and its ${provider.exam_count} exams`,
                        })
                      }
                    >
                      <Icon name="trash" />
                      Delete for good
                    </button>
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
                  <td>
                    <span className="exam-code">{exam.code}</span> {exam.title}{' '}
                    <span className="hint">
                      {exam.question_count} questions · deleted {formatDateTime(exam.deleted_at)}
                    </span>
                  </td>
                  <td className="catalog-actions">
                    <button
                      type="button"
                      className="card-action"
                      onClick={() => run('exam', exam.slug, `${exam.code} restored.`)}
                    >
                      <Icon name="undo" />
                      Restore
                    </button>
                    <button
                      type="button"
                      className="card-action is-danger"
                      onClick={() =>
                        setDialog({
                          kind: 'exam',
                          id: exam.slug,
                          name: exam.code,
                          text: `${exam.title} with all its questions`,
                        })
                      }
                    >
                      <Icon name="trash" />
                      Delete for good
                    </button>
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
          {data.questions_total > data.questions.length && (
            <p className="hint">
              Showing the newest {data.questions.length} of {data.questions_total}.
            </p>
          )}
          <table className="data-table">
            <tbody>
              {data.questions.map(question => (
                <tr key={question.id}>
                  <td>
                    <span className="exam-code">{question.exam_code}</span> #{question.number}{' '}
                    <span className="hint">
                      · {TYPE_LABELS[question.type]} · deleted {formatDateTime(question.deleted_at)}
                      {question.deleted_by ? ` by ${question.deleted_by}` : ''}
                    </span>
                    <div className="problem-preview">{preview(question.stem)}</div>
                  </td>
                  <td className="catalog-actions">
                    <button type="button" className="card-action" onClick={() => view(question)}>
                      <Icon name="eye" />
                      View
                    </button>
                    <button
                      type="button"
                      className="card-action"
                      onClick={() =>
                        run('question', question.id, `Question ${question.number} of ${question.exam_code} restored.`)
                      }
                    >
                      <Icon name="undo" />
                      Restore
                    </button>
                    <button
                      type="button"
                      className="card-action is-danger"
                      onClick={() =>
                        setDialog({
                          kind: 'question',
                          id: question.id,
                          name: `question ${question.number} of ${question.exam_code}`,
                          text: `question ${question.number} of ${question.exam_code}`,
                          isLight: true,
                        })
                      }
                    >
                      <Icon name="trash" />
                      Delete for good
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {viewing && (
        <QuestionPreviewDialog
          question={viewing.full}
          title={`${viewing.exam_code} #${viewing.number} (deleted)`}
          onClose={() => setViewing(null)}
        >
          <button
            type="button"
            className="button button-primary"
            onClick={() => {
              const { id, number, exam_code: code } = viewing;
              setViewing(null);
              run('question', id, `Question ${number} of ${code} restored.`);
            }}
          >
            <Icon name="undo" />
            Restore
          </button>
        </QuestionPreviewDialog>
      )}
      {dialog?.isLight && (
        <ConfirmDialog
          title={`Delete ${dialog.name} for good?`}
          message="Its progress entries and uploaded images go too. This cannot be undone."
          confirmLabel="Delete for good"
          onConfirm={async () => {
            await api.purgeDeleted(dialog.kind, dialog.id);
            setMessage(`Deleted ${dialog.name} for good.`);
            deleted.reload();
            onChanged();
          }}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog && !dialog.isLight && (
        <ConfirmDeleteDialog
          title={`Delete ${dialog.name} for good?`}
          confirmText={dialog.name}
          actionLabel="Delete for good"
          warning={
            'This removes the questions, panels, PDFs, progress, exam history, images and maintainer assignments ' +
            'that belong to it. It cannot be undone.'
          }
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await api.purgeDeleted(dialog.kind, dialog.id);
            setDialog(null);
            setMessage(`${dialog.name} deleted for good.`);
            deleted.reload();
            onChanged();
          }}
        >
          <p>
            This permanently deletes <strong>{dialog.text}</strong>.
          </p>
        </ConfirmDeleteDialog>
      )}
    </section>
  );
}
