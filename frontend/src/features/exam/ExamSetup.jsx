import { useState } from 'react';
import { analytics } from '../../shared/lib/usageEvents.js';
import { api } from '../../shared/lib/api.js';
import useAction from '../../shared/hooks/useAction.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import { defaultMinutes, DEFAULT_QUESTIONS, weightsBody } from '../../domain/exam/examMode.js';
import Icon from '../../shared/ui/Icon.jsx';
import StudyOptions from '../../domain/study/StudyOptions.jsx';
import { shuffleQuestion } from '../../domain/question/shuffleOptions.js';
import { useAuth } from '../../shared/session/auth.jsx';

export default function ExamSetup({ exam, onStarted }) {
  const includeUnverified = useAuth().user.preferences.unverified_exam;
  const available = exam.status_counts.Verified + (includeUnverified ? exam.status_counts.Unverified : 0);
  const [count, setCount] = useState(Math.min(DEFAULT_QUESTIONS, available));
  const [minutes, setMinutes] = useState(defaultMinutes(Math.min(DEFAULT_QUESTIONS, available)));
  const [weights, setWeights] = useState({});
  const starting = useAction();
  const mixSeed = useAuth().user.preferences.mix_exam;
  const isValid =
    Number.isInteger(count) &&
    count >= 1 &&
    count <= available &&
    Number.isInteger(minutes) &&
    minutes >= 1 &&
    minutes <= 360;

  function changeCount(value) {
    setCount(value);
    if (Number.isInteger(value) && value >= 1) setMinutes(defaultMinutes(value));
  }

  function start(event) {
    event.preventDefault();
    return starting.run(async () => {
      const body = {
        count,
        include_unverified: includeUnverified,
        ...(weightsBody(weights) ? { weights: weightsBody(weights) } : {}),
      };
      const started = await api.startExam(exam.slug, body);
      analytics.trackEvent('exam_started', { questions: body.count ?? 0 });
      const questions = mixSeed
        ? started.questions.map(question => shuffleQuestion(question, mixSeed))
        : started.questions;
      onStarted({ ...started, questions }, minutes * 60);
    });
  }

  return (
    <form className="exam-panel exam-setup" onSubmit={start}>
      <h2 className="panel-title">Exam settings</h2>
      <p className="hint">
        You see no solutions until the end. The questions are random: one case study first, one scenario last, the rest
        spread over the areas.
      </p>
      <div className="exam-setup-fields">
        <label className="field">
          Questions (1 to {available})
          <input
            className="editor-input"
            type="number"
            min="1"
            max={available}
            value={Number.isNaN(count) ? '' : count}
            onChange={event => changeCount(event.target.valueAsNumber)}
          />
        </label>
        <label className="field">
          Time in minutes
          <input
            className="editor-input"
            type="number"
            min="1"
            max="360"
            value={Number.isNaN(minutes) ? '' : minutes}
            onChange={event => setMinutes(event.target.valueAsNumber)}
          />
        </label>
      </div>
      <StudyOptions mode="exam" />
      {exam.areas.length > 1 && (
        <details className="exam-weights">
          <summary>Choose how the questions are spread over the areas</summary>
          <p className="hint">
            Leave everything empty for an equal spread. Weights are relative (3 and 1 gives three times as many
            questions from the first area). If an area has too few questions, the others fill up.
          </p>
          <ul className="area-list">
            {exam.areas.map(area => (
              <li key={area.id}>
                <label htmlFor={`weight-${area.id}`}>
                  {area.name || 'No area'} <span className="area-count">{area.count} available</span>
                </label>
                <input
                  id={`weight-${area.id}`}
                  className="editor-input exam-weight"
                  type="number"
                  min="0"
                  step="any"
                  placeholder="equal"
                  value={weights[area.id] ?? ''}
                  onChange={event => setWeights(current => ({ ...current, [area.id]: event.target.value }))}
                />
              </li>
            ))}
          </ul>
        </details>
      )}
      <ErrorNote error={starting.error} />
      <div className="exam-actions">
        <button type="submit" className="button button-primary" disabled={!isValid || starting.isBusy}>
          {starting.isBusy ? (
            'Preparing…'
          ) : (
            <>
              <Icon name="arrow-right" />
              Start exam
            </>
          )}
        </button>
      </div>
    </form>
  );
}
