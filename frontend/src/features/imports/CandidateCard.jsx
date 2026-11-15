import { useState } from 'react';
import { candidateQuestion, issueChips } from './importStatus.js';
import { MatchCard } from '../question-form/SimilarPanel.jsx';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import CompareDialog from './CompareDialog.jsx';
import SourcePages, { importPages } from '../../domain/question/SourcePages.jsx';
import Chip from '../../shared/ui/Chip.jsx';
import Icon from '../../shared/ui/Icon.jsx';

const DECISION_CHIPS = {
  accepted: ['To add', 'primary'],
  discarded: ['Discarded', 'neutral'],
  added: ['Added', 'success'],
};

/** One question of an import: what it says, what to watch out for, its closest existing questions, and the decision. */
export default function CandidateCard({ jobId, item, thresholds, areas = [], isBusy, onDecide, onEdit, onAreaChange }) {
  const [viewed, setViewed] = useState(null);
  const chips = issueChips(item, thresholds);
  const [decisionText, decisionTone] = DECISION_CHIPS[item.decision] ?? [];
  const hasStrongMatch = item.matches.some(match => match.score >= thresholds.threshold);
  const hasSide = item.matches.length > 0 || item.pages?.length > 0;
  const hasErrors = Object.keys(item.errors).length > 0;

  return (
    <article className={`import-item is-${item.decision}`} aria-label={`Question ${item.index + 1}`}>
      <div className="import-item-bar">
        <span className="chip">#{item.index + 1}</span>
        {decisionText && (
          <Chip tone={decisionTone}>
            {decisionText}
            {item.decision === 'added' && item.number ? ` as #${item.number}` : ''}
          </Chip>
        )}
        {areas.length > 0 && (item.decision === 'pending' || item.decision === 'accepted') && (
          <select
            className="import-area"
            aria-label={`Area of question ${item.index + 1}`}
            value={item.draft.area_id || ''}
            disabled={isBusy}
            onChange={event => onAreaChange(item, Number(event.target.value))}
          >
            <option value="" disabled>
              No area
            </option>
            {areas.map(area => (
              <option key={area.id} value={area.id}>
                {area.name}
              </option>
            ))}
          </select>
        )}
        <span className="import-item-actions">
          {item.decision === 'pending' && (
            <>
              <button
                type="button"
                className="button button-primary"
                disabled={isBusy || hasErrors}
                title={hasErrors ? 'Fix the problems first' : undefined}
                onClick={() => onDecide(item, 'accepted')}
              >
                <Icon name="plus" />
                Add
              </button>
              <button type="button" className="button button-text" disabled={isBusy} onClick={() => onEdit(item)}>
                <Icon name="edit" />
                Edit
              </button>
              <button
                type="button"
                className="button button-text"
                disabled={isBusy}
                onClick={() => onDecide(item, 'discarded')}
              >
                <Icon name="close" />
                Discard
              </button>
            </>
          )}
          {(item.decision === 'accepted' || item.decision === 'discarded') && (
            <button
              type="button"
              className="button button-text"
              disabled={isBusy}
              onClick={() => onDecide(item, 'pending')}
            >
              <Icon name="undo" />
              {item.decision === 'accepted' ? 'Undo' : 'Restore'}
            </button>
          )}
        </span>
      </div>
      {chips.length > 0 && (
        <ul className="import-notes" aria-label="What to check">
          {chips.map(chip => (
            <li key={`${chip.tone}-${chip.text}`} className={`import-note import-note-${chip.tone}`}>
              {chip.text}
            </li>
          ))}
        </ul>
      )}
      <div className={`import-item-body ${hasSide ? 'has-side' : ''}`}>
        <QuestionCard question={candidateQuestion(item)} isRevealedByDefault isExplanationOpen />
        {hasSide && (
          <div className="import-side">
            {item.matches.length > 0 && (
              <details className="import-matches" open>
                <summary>
                  Closest existing questions ({item.matches.length}){hasStrongMatch ? ' · possible duplicate' : ''}
                </summary>
                <ul className="similar-list">
                  {item.matches.map(match => (
                    <MatchCard key={match.question.id} match={match} thresholds={thresholds} onView={setViewed} />
                  ))}
                </ul>
              </details>
            )}
            <SourcePages pages={importPages(jobId, item.pages)} />
          </div>
        )}
      </div>
      {viewed && <CompareDialog item={item} match={viewed} onClose={() => setViewed(null)} />}
    </article>
  );
}
