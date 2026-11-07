import { useState } from 'react';
import { TYPE_LABELS } from '../../domain/question/questionTypes.js';
import { compareChoices, matchBand, matchLabel } from '../../domain/question/similarity.js';
import { preview } from '../../shared/lib/textPreview.js';
import QuestionCard from '../../domain/question/QuestionCard.jsx';

const MESSAGES = {
  idle: 'Start typing the question text to check for similar questions.',
  checking: 'Checking for similar questions…',
  unavailable: 'Similarity check unavailable',
  disabled: 'Similar-question search is not set up.',
};

export function MatchCard({ match, thresholds, onView }) {
  const { question, score } = match;
  const area = question.area?.name ?? question.area;
  return (
    <li className="similar-card">
      <span className={`chip ${matchBand(score, thresholds) === 'strong' ? 'chip-danger' : 'chip-warning'}`}>
        {matchLabel(score, thresholds)}
      </span>
      <p className="similar-stem">{preview(question.stem ?? '', 200)}</p>
      <div className="similar-chips">
        <span className="chip">#{question.number}</span>
        <span className="chip">{TYPE_LABELS[question.type] ?? question.type}</span>
        {area && <span className="chip">{area}</span>}
        {question.status && (
          <span className={`chip ${question.status === 'Verified' ? 'chip-success' : 'chip-danger'}`}>
            {question.status}
          </span>
        )}
        {question.retired && <span className="chip chip-warning">Retired</span>}
        <button type="button" className="button button-text similar-view" onClick={() => onView(match)}>
          View
        </button>
      </div>
    </li>
  );
}

/**
 * The draft and one of its closest existing questions side by side, like a diff; a picker chooses
 * among the three best.
 */
export default function SimilarPanel({ similar, examCode, draft }) {
  const [selectedId, setSelectedId] = useState(null);
  const { status, results, thresholds } = similar;
  const { top, selected } = compareChoices(results, selectedId);
  const hasResults = top.length > 0 && (status === 'ready' || status === 'checking');
  const summary =
    status === 'ready'
      ? results.length
        ? `${results.length} similar ${results.length === 1 ? 'question' : 'questions'} found` +
          (results.length > top.length ? `, the ${top.length} closest shown` : '')
        : 'No similar questions found.'
      : MESSAGES[status];
  return (
    <div className="similar-panel">
      <div aria-live="polite">
        <p className={`similar-summary ${hasResults ? 'is-warning' : ''}`}>{summary}</p>
        {status === 'checking' && results.length > 0 && (
          <p className="hint">Showing the last results until the check finishes.</p>
        )}
      </div>
      {hasResults && (
        <>
          <div className="compare-picker" role="group" aria-label="Closest questions">
            {top.map(match => (
              <button
                key={match.question.id}
                type="button"
                className={`compare-pick ${match === selected ? 'is-active' : ''}`}
                aria-pressed={match === selected}
                onClick={() => setSelectedId(match.question.id)}
              >
                <span>#{match.question.number}</span>
                <span
                  className={`chip ${matchBand(match.score, thresholds) === 'strong' ? 'chip-danger' : 'chip-warning'}`}
                >
                  {matchLabel(match.score, thresholds)}
                </span>
              </button>
            ))}
          </div>
          <div className="compare-grid">
            <section className="compare-side" aria-label="Your draft">
              <h3 className="compare-title">Your draft</h3>
              <QuestionCard key={draft.type} question={draft} isRevealedByDefault isExplanationOpen />
            </section>
            <section className="compare-side" aria-label={`Existing question ${selected.question.number}`}>
              <h3 className="compare-title">
                {examCode} #{selected.question.number} · {selected.question.status}
                {selected.question.retired ? ' · Retired' : ''}
              </h3>
              <QuestionCard
                key={selected.question.id}
                question={{ ...selected.question, can_edit: false, can_delete: false, can_verify: false }}
                isRevealedByDefault
                isExplanationOpen
              />
            </section>
          </div>
        </>
      )}
    </div>
  );
}
