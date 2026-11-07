import { useMemo, useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import useFetch from '../../shared/hooks/useFetch.js';
import AreaEditor from '../../domain/exam/AreaEditor.jsx';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ExamPicker from './ExamPicker.jsx';
import Status from '../../shared/ui/Status.jsx';

/**
 * Rename, add and reorder the areas of an exam the person maintains (admins: every exam, and they
 * may also remove one).
 */
export default function AreasTab({ exam, onExamChange, onChanged }) {
  const { user } = useAuth();
  const [isDirty, setIsDirty] = useState(false);
  const [pendingExam, setPendingExam] = useState(null);
  const exams = useFetch(api.allExams, []);
  const mine = useMemo(
    () => (exams.data ?? []).filter(item => user.is_admin || user.maintained_exams?.includes(item.slug)),
    [exams.data, user],
  );

  const choose = next => (isDirty ? setPendingExam(next) : onExamChange(next));

  return (
    <section className="areas-tab">
      <div className="toolbar">
        <ExamPicker exams={mine} exam={exam} onChange={choose} searchLabel="Search exams for areas" />
      </div>
      <Status fetch={exams} />
      {!exam && mine.length > 0 && <p className="message">Choose an exam to edit its areas.</p>}
      {!exam && exams.data && mine.length === 0 && <p className="message">You do not maintain any exam.</p>}
      {exam && (
        <AreaEditor key={exam} exam={exam} canRemove={user.is_admin} onChanged={onChanged} onDirtyChange={setIsDirty} />
      )}
      {pendingExam !== null && (
        <ConfirmDialog
          title="Discard unsaved changes?"
          message="The areas you edited are not saved. Switching to another exam drops them."
          confirmLabel="Discard changes"
          onConfirm={() => {
            onExamChange(pendingExam);
            setIsDirty(false);
          }}
          onClose={() => setPendingExam(null)}
        />
      )}
    </section>
  );
}
