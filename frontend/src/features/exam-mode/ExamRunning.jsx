import { useState } from 'react';
import {
  formatClock,
  isScenario,
  reachableIndexes,
  remainingSeconds,
  stepBackTarget,
} from '../../domain/exam/examMode.js';
import { isShown, responseOf, unansweredCount } from './examFlow.js';
import { isAnswered } from '../../domain/question/grading.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ExamQuestion from './ExamQuestion.jsx';
import Overview from './Overview.jsx';
import QuestionNav from './QuestionNav.jsx';
import ScenarioWarning from './ScenarioWarning.jsx';
import Icon from '../../shared/ui/Icon.jsx';

const LOW_TIME_SECONDS = 300;

/** The exam while the clock runs: one question at a time, or the overview of all of them. */
export default function ExamRunning({ session, now, actions }) {
  const [confirming, setConfirming] = useState(null);
  const remaining = remainingSeconds(session.deadline, now);
  const reachable = reachableIndexes(session.questions, session.locked, session.index, isShown(session));
  const clock = (
    <span className={`exam-clock ${remaining <= LOW_TIME_SECONDS ? 'is-low' : ''}`} role="timer" aria-label="Time left">
      {formatClock(remaining)}
    </span>
  );
  const open = unansweredCount(session);
  const dialog =
    confirming === 'finish' ? (
      <ConfirmDialog
        title="Finish the exam?"
        message={
          open
            ? `${open} question${open === 1 ? ' is' : 's are'} unanswered and will count as zero.`
            : 'Every question has an answer.'
        }
        confirmLabel="Finish exam"
        onConfirm={() => actions.finish('submitted')}
        onClose={() => setConfirming(null)}
      />
    ) : (
      confirming === 'abandon' && (
        <ConfirmDialog
          title="Abandon this exam?"
          message="Nothing is saved."
          confirmLabel="Abandon"
          onConfirm={actions.discard}
          onClose={() => setConfirming(null)}
        />
      )
    );

  if (session.phase === 'overview') {
    return (
      <>
        <div className="runner-controls exam-bar">
          <span>Overview</span>
          {clock}
        </div>
        <Overview
          questions={session.questions}
          responses={session.responses}
          locked={session.locked}
          reachable={reachable}
          onOpen={actions.openFromOverview}
          onBack={actions.backFromOverview}
          onFinish={() => setConfirming('finish')}
        />
        {dialog}
      </>
    );
  }

  const question = session.questions[session.index];
  const isLast = session.index === session.questions.length - 1;
  const answered = session.questions.filter(
    item => item.type !== 'answer_reveal' && isAnswered(item, responseOf(session, item)),
  ).length;
  const stepBack = stepBackTarget(session.questions, session.index);
  const isWarningShown = isScenario(question) && !session.scenarioAcknowledged;
  return (
    <>
      <div className="runner-controls exam-bar">
        <span>
          Question {session.index + 1} of {session.questions.length} · {answered} answered
        </span>
        {clock}
        <button type="button" className="button button-text" onClick={() => setConfirming('abandon')}>
          Abandon
        </button>
        <button type="button" className="button button-text" onClick={actions.openOverview}>
          Overview
        </button>
      </div>
      {isWarningShown && (
        <ScenarioWarning
          onContinue={() => actions.update({ scenarioAcknowledged: true })}
          onStepBack={stepBack >= 0 ? () => actions.goTo(stepBack) : undefined}
        />
      )}
      {!isWarningShown && (
        <>
          {isScenario(question) && (
            <p className="note" role="note">
              Scenario question: once you leave it you cannot come back to it.
            </p>
          )}
          <ExamQuestion
            key={question.number}
            question={question}
            response={responseOf(session, question)}
            onChange={next => actions.answer(question, next)}
            index={session.index}
            total={session.questions.length}
          />
        </>
      )}
      <div className="exam-actions exam-steps">
        <button
          type="button"
          className="button button-text"
          disabled={!reachable.has(session.index - 1)}
          onClick={() => actions.goTo(session.index - 1)}
        >
          Previous
        </button>
        {isLast ? (
          <button type="button" className="button button-primary" onClick={actions.openOverview}>
            <Icon name="check" />
            Finish exam
          </button>
        ) : (
          <button
            type="button"
            className="button button-primary"
            disabled={!reachable.has(session.index + 1)}
            onClick={() => actions.goTo(session.index + 1)}
          >
            Next
          </button>
        )}
      </div>
      <QuestionNav
        questions={session.questions}
        responses={session.responses}
        locked={session.locked}
        reachable={reachable}
        current={session.index}
        onGo={actions.goTo}
      />
      {dialog}
    </>
  );
}
