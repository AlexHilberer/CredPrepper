import { useState } from 'react';
import { Link } from 'react-router-dom';
import PreviousVersion from '../../domain/question/PreviousVersion.jsx';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import CheckResult from '../../domain/check/CheckResult.jsx';
import { excerpt } from '../../domain/check/checks.js';

/** One question in the Checks list: its text as the title, the full question when opened, and its check. */
export default function CheckRow({ row, isAdmin, isPicked, onPick, showExam, onRestored }) {
  const [isOpen, setIsOpen] = useState(false);
  const { question } = row;
  return (
    <li className="check-row">
      {isAdmin && (
        <input
          type="checkbox"
          className="check-pick"
          aria-label={`Select question ${question.number} of ${row.exam_code}`}
          checked={isPicked}
          onChange={onPick}
        />
      )}
      <div className="check-row-body">
        <button type="button" className="check-title" aria-expanded={isOpen} onClick={() => setIsOpen(open => !open)}>
          <span className="check-excerpt">{excerpt(question.stem, 200) || `Question ${question.number}`}</span>
        </button>
        <div className="check-row-head">
          {showExam && <span className="chip">{row.exam_code}</span>}
          <span className="chip">{question.type}</span>
          <Link to={`/${row.provider_slug}/${row.exam_slug}/questions/${row.id}/edit?review=1`}>
            #{question.number} · Edit
          </Link>
        </div>
        {isOpen && <QuestionCard question={{ ...question, can_edit: false }} isRevealedByDefault isExplanationOpen />}
        {row.check && <CheckResult check={row.check} isStale={row.check.stale} />}
        <PreviousVersion question={question} onRestored={onRestored} />
      </div>
    </li>
  );
}
