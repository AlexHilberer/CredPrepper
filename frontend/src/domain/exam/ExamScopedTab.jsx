import ExamPicker from './ExamPicker.jsx';
import Status from '../../shared/ui/Status.jsx';

/**
 * A picker over the exams a person maintains (`scope` from `useMaintainedExams`; `showPicker={false}` when the
 * page already has one) with the loading, error and empty states; `children` show once an exam is chosen.
 */
export default function ExamScopedTab({
  scope,
  exam,
  onExamChange,
  searchLabel,
  chooseMessage,
  noneMessage = 'You do not maintain any exam.',
  showPicker = true,
  className,
  children,
}) {
  return (
    <section className={className}>
      {showPicker && (
        <div className="toolbar">
          <ExamPicker exams={scope.mine} exam={exam} onChange={onExamChange} searchLabel={searchLabel} />
        </div>
      )}
      <Status isLoading={scope.isLoading} error={scope.error} />
      {!exam && chooseMessage && scope.mine.length > 0 && <p className="message">{chooseMessage}</p>}
      {!exam && scope.isLoaded && scope.mine.length === 0 && <p className="message">{noneMessage}</p>}
      {exam && children}
    </section>
  );
}
