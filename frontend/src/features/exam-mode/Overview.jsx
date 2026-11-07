import { answerState } from '../../domain/exam/examMode.js';
import { emptyResponse } from '../../domain/question/grading.js';
import { typeLabel } from '../../domain/question/questionTypes.js';
import Icon from '../../shared/ui/Icon.jsx';

const STATE_TEXT = {
  answered: ['Answered', 'success'],
  open: ['Not answered', 'danger'],
  selfcheck: ['You grade it after the exam', 'muted'],
  locked: ['Locked, cannot be reopened', 'muted'],
};

export default function Overview({ questions, responses, locked, reachable, onOpen, onBack, onFinish }) {
  const states = questions.map(question =>
    answerState(question, responses[question.number] ?? emptyResponse(question), locked.includes(question.number)),
  );
  const open = states.filter(state => state === 'open').length;
  return (
    <>
      <h1>Review your answers</h1>
      <p className="editor-intro">
        {open === 0
          ? 'Every question has an answer.'
          : `${open} question${open === 1 ? ' has' : 's have'} no answer yet and will count as zero.`}{' '}
        The clock is still running. Open a question to change your answer; scenario questions you already left stay
        locked.
      </p>
      <section className="exam-panel admin-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Type</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {questions.map((question, index) => {
              const [text, tone] = STATE_TEXT[states[index]];
              return (
                <tr key={question.number}>
                  <td>{index + 1}</td>
                  <td>
                    {typeLabel(question)}
                    {question.panel && (
                      <span className="hint"> · {question.panel.kind === 'scenario' ? 'scenario' : 'case study'}</span>
                    )}
                  </td>
                  <td>
                    <span className={`chip chip-${tone}`}>{text}</span>
                  </td>
                  <td className="catalog-actions">
                    {reachable.has(index) && (
                      <button type="button" className="card-action" onClick={() => onOpen(index)}>
                        Open
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
      <div className="exam-actions">
        <button type="button" className="button button-primary" onClick={onFinish}>
          <Icon name="check" />
          Finish exam
        </button>
        <button type="button" className="button button-text" onClick={onBack}>
          Back to the questions
        </button>
      </div>
    </>
  );
}
