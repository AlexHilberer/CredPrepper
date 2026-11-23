import { Link } from 'react-router-dom';
import { formatClock, isPassed, scoreExam } from '../../domain/exam/examMode.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import PageTitle from '../../shared/ui/PageTitle.jsx';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import useQuestionFlags from '../../domain/question/useQuestionFlags.jsx';

export default function ExamResult({ session, examSlug, backUrl, onRetry, attempt, studied }) {
  const flags = useQuestionFlags(examSlug);
  const score = scoreExam(session.questions, session.responses, session.selfGrades);
  const passed = isPassed(score.points, score.max, session.passPercent);
  return (
    <>
      <PageTitle to={backUrl}>Exam result</PageTitle>
      <section className={`exam-panel exam-verdict ${passed ? 'is-passed' : 'is-failed'}`}>
        <span className={`chip ${passed ? 'chip-success' : 'chip-danger'}`}>{passed ? 'Passed' : 'Not passed'}</span>
        <strong className="exam-score">
          {score.points} / {score.max} points · {score.percent}%
        </strong>
        <p className="hint">
          You need {session.passPercent}% of the total to pass; single areas do not matter. Time used:{' '}
          {formatClock(session.usedSeconds)} of {formatClock(session.limit)}
          {session.finishedBy === 'time_up' ? ' (time ran out, unanswered questions count as zero)' : ''}.
        </p>
      </section>
      {attempt.error && (
        <div className="exam-panel">
          <ErrorNote error={attempt.error} />
          <p className="hint">This result is not saved in your exam history yet.</p>
          <button type="button" className="button button-primary" onClick={attempt.retry} disabled={attempt.isSaving}>
            {attempt.isSaving ? 'Saving…' : 'Retry saving'}
          </button>
        </div>
      )}
      <section className="exam-panel admin-card">
        <h2 className="panel-title">Score by area</h2>
        <table className="data-table">
          <thead>
            <tr>
              <th>Group</th>
              <th className="number">Points</th>
              <th className="number">Share</th>
            </tr>
          </thead>
          <tbody>
            {score.groups.map(group => (
              <tr key={group.label}>
                <td>{group.label}</td>
                <td className="number">
                  {group.points} / {group.max}
                </td>
                <td className="number">{group.percent}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <div className="exam-actions">
        <button type="button" className="button button-primary" onClick={onRetry}>
          New exam
        </button>
        <Link to={backUrl} className="button button-text">
          Back to the exam page
        </Link>
      </div>
      <h2 className="section-title">Review</h2>
      <div className="question-list">
        {session.questions.map(question => (
          <QuestionCard
            key={question.number}
            question={{ ...question, can_edit: false, can_delete: false }}
            isRevealedByDefault
            initialResponse={session.responses[question.number]}
            study={studied.forQuestion(question.number) ?? undefined}
            {...flags.cardProps(question)}
          />
        ))}
      </div>
      {flags.dialog}
    </>
  );
}
