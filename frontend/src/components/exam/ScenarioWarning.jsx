export default function ScenarioWarning({ onContinue, onStepBack }) {
  return (
    <section className="exam-panel scenario-warning" role="alertdialog" aria-labelledby="scenario-warning-title">
      <h2 id="scenario-warning-title" className="panel-title">
        Scenario questions start here
      </h2>
      <p>
        Once you leave a scenario question you <strong>cannot return</strong> to it, and you cannot go back to any other
        scenario question. There is no review for these, because they often show the same scenario with a different
        proposed solution.
      </p>
      <p>When the scenario questions are done, you can open any other question again while time is left.</p>
      <div className="exam-actions">
        <button type="button" className="button button-primary" onClick={onContinue}>
          I understand, show the first question
        </button>
        {onStepBack && (
          <button type="button" className="button button-text" onClick={onStepBack}>
            Not yet, go back
          </button>
        )}
      </div>
    </section>
  );
}
