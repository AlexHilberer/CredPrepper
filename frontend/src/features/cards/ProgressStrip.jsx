export default function ProgressStrip({ counts, total }) {
  return (
    <p className="cards-strip" role="status">
      <span>
        <strong>{counts.seen}</strong> seen · {total} in scope
      </span>
      <span className="chip chip-success">{counts.good} good</span>
      <span className="chip chip-warning">{counts.partial} partly</span>
      <span className="chip chip-danger">{counts.wrong} wrong</span>
    </p>
  );
}
