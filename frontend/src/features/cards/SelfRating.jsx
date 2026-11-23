import { SELF_RATINGS } from './session.js';

/** For cards that cannot be graded: the person rates themselves after looking at the solution. */
export default function SelfRating({ onRate }) {
  return (
    <div className="cards-rating">
      <p className="hint">Show the solution, then rate yourself.</p>
      <div className="cards-actions">
        {SELF_RATINGS.map(rating => (
          <button key={rating.label} type="button" className="button" onClick={() => onRate(rating.result)}>
            {rating.label}
          </button>
        ))}
      </div>
    </div>
  );
}
