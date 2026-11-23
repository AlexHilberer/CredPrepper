import { boxDistribution } from './summary.js';

export default function KnowledgeBoxes({ study, questionCount }) {
  return (
    <section className="exam-panel" aria-label="How well I know the questions">
      <h2 className="panel-title">How well I know the questions</h2>
      <dl className="stats-boxes">
        {boxDistribution(study.boxes, questionCount).map(({ value, label, count }) => (
          <div key={value} className={`stats-box stats-box-${value}`}>
            <dt>{label}</dt>
            <dd>{count}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
