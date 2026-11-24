import { Link } from 'react-router-dom';
import { poolDistribution } from './session.js';

export default function Summary({ counts, numbers, boxes, isRemembered, examUrl, onAgain }) {
  return (
    <section className="exam-panel cards-summary">
      <h2>Session summary</h2>
      <p>
        You saw <strong>{counts.seen}</strong> {counts.seen === 1 ? 'card' : 'cards'}: {counts.good} good,{' '}
        {counts.partial} partly right, {counts.wrong} wrong.
      </p>
      {isRemembered ? (
        <>
          <h3>How well you know these {numbers.length} questions</h3>
          <ul className="cards-distribution">
            {poolDistribution(numbers, boxes).map(group => (
              <li key={group.value}>
                <strong>{group.count}</strong> {group.label} ({group.percent}%)
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="hint">Nothing was remembered, so there is no memory to show.</p>
      )}
      <div className="cards-actions">
        <button type="button" className="button button-primary" onClick={onAgain}>
          Study again
        </button>
        <Link to={examUrl} className="button button-text">
          Back to the exam page
        </Link>
      </div>
    </section>
  );
}
