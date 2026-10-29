import { useState } from 'react';
import { TYPE_LABELS } from '../../questionTypes.js';
import { matchBand, matchLabel } from '../../similarity.js';
import { preview } from '../../textPreview.js';
import QuestionPreviewDialog from '../QuestionPreviewDialog.jsx';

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
      <span className={`chip ${matchBand(score, thresholds) === 'strong' ? 'chip-danger' : 'chip-warning'}`}>{matchLabel(score, thresholds)}</span>
      <p className="similar-stem">{preview(question.stem ?? '', 200)}</p>
      <div className="similar-chips">
        <span className="chip">#{question.number}</span>
        <span className="chip">{TYPE_LABELS[question.type] ?? question.type}</span>
        {area && <span className="chip">{area}</span>}
        {question.status && <span className={`chip ${question.status === 'Verified' ? 'chip-success' : 'chip-danger'}`}>{question.status}</span>}
        {question.retired && <span className="chip chip-warning">Retired</span>}
        <button type="button" className="button button-text similar-view" onClick={() => onView(match)}>View</button>
      </div>
    </li>
  );
}

/** Questions that look like the draft; the live region announces the count. */
export default function SimilarPanel({ similar, examCode }) {
  const [viewed, setViewed] = useState(null);
  const { status, results, thresholds } = similar;
  const hasResults = status === 'ready' && results.length > 0;
  const summary = status === 'ready'
    ? (results.length ? `${results.length} similar ${results.length === 1 ? 'question' : 'questions'} found` : 'No similar questions found.')
    : MESSAGES[status];
  return (
    <div className="similar-panel">
      <div aria-live="polite">
        <p className={`similar-summary ${hasResults ? 'is-warning' : ''}`}>{summary}</p>
        {status === 'checking' && results.length > 0 && <p className="hint">Showing the last results until the check finishes.</p>}
      </div>
      {(hasResults || (status === 'checking' && results.length > 0)) && (
        <ul className="similar-list">
          {results.map(match => <MatchCard key={match.question.id} match={match} thresholds={thresholds} onView={setViewed} />)}
        </ul>
      )}
      {viewed && (
        <QuestionPreviewDialog question={viewed.question} title={`Question #${viewed.question.number}`} onClose={() => setViewed(null)}>
          <span className="similar-note">{examCode} #{viewed.question.number}</span>
        </QuestionPreviewDialog>
      )}
    </div>
  );
}
