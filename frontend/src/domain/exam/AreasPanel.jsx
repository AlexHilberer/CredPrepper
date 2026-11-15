import { useState } from 'react';
import { useAuth } from '../../shared/session/auth.jsx';
import useMaintainedExams from '../../shared/hooks/useMaintainedExams.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import AreaEditor from './AreaEditor.jsx';
import ExamScopedTab from './ExamScopedTab.jsx';

/**
 * Rename, add and reorder the areas of an exam the person maintains (admins: every exam, and they
 * may also remove one).
 */
export default function AreasPanel({ exam, onExamChange, onChanged }) {
  const { user } = useAuth();
  const [isDirty, setIsDirty] = useState(false);
  const [pendingExam, setPendingExam] = useState(null);
  const scope = useMaintainedExams();

  const choose = next => (isDirty ? setPendingExam(next) : onExamChange(next));

  return (
    <>
      <ExamScopedTab
        className="areas-tab"
        scope={scope}
        exam={exam}
        onExamChange={choose}
        searchLabel="Search exams for areas"
        chooseMessage="Choose an exam to edit its areas."
      >
        <AreaEditor key={exam} exam={exam} canRemove={user.is_admin} onChanged={onChanged} onDirtyChange={setIsDirty} />
      </ExamScopedTab>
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
    </>
  );
}
