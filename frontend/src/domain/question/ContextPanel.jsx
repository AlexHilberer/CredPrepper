import RichText from '../../shared/ui/RichText.jsx';

export default function ContextPanel({ panel }) {
  return (
    <details className="context-panel">
      <summary>
        <span className="chip chip-primary">{panel.kind === 'case_study' ? 'Case study' : 'Scenario'}</span>
        <span className="context-title">{panel.title}</span>
      </summary>
      <RichText html={panel.html || undefined} markdown={panel.markdown} className="context-body" />
    </details>
  );
}
