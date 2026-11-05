import { importStep, STEPS } from '../../importStatus.js';

/** Where an import is in its flow: upload, details, processing, review. */
export default function ImportSteps({ job }) {
  const current = STEPS.findIndex(step => step.id === importStep(job));
  const isFinished = job.status === 'done';
  return (
    <ol className="import-steps" aria-label="Import steps">
      {STEPS.map((step, index) => {
        const state = isFinished || index < current ? 'is-done' : index === current ? 'is-current' : '';
        return (
          <li key={step.id} className={state} aria-current={index === current && !isFinished ? 'step' : undefined}>
            <span className="import-step-number" aria-hidden="true">
              {state === 'is-done' ? '✓' : index + 1}
            </span>
            <span>{step.label}</span>
          </li>
        );
      })}
    </ol>
  );
}
