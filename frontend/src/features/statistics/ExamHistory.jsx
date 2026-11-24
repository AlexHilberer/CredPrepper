import AttemptHistory from '../../domain/exam/AttemptHistory.jsx';
import useAttempts from '../../domain/exam/useAttempts.js';
import SectionTitle from './SectionTitle.jsx';

/** The recorded exams, with delete one or all. */
export default function ExamHistory({ examSlug }) {
  const attempts = useAttempts(examSlug);
  if (!attempts.data?.length) return null;
  return (
    <section className="exam-panel" aria-label="Exam history">
      <SectionTitle icon="clock">Exam history</SectionTitle>
      <AttemptHistory examSlug={examSlug} attempts={attempts} embedded />
    </section>
  );
}
