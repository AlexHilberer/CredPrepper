import { boxDistribution } from './summary.js';
import SectionTitle from './SectionTitle.jsx';

export default function KnowledgeBoxes({ study, questionCount }) {
  return (
    <section className="exam-panel" aria-label="How well I know the questions">
      <SectionTitle icon="chart">How well I know the questions</SectionTitle>
      <p className="hint">
        Poor, Medium and Good come from your answers in every mode, and index cards use the same memory.
      </p>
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
