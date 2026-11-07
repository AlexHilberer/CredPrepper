import { useId } from 'react';
import { sectionStatus } from './editorProblems.js';
import HelpTip from '../../shared/ui/HelpTip.jsx';

const TONES = { danger: 'chip-danger', success: 'chip-success', primary: 'chip-primary', neutral: '' };

/** A numbered form section; `collapsedLabel` shows a single row instead of the content until `onOpen`. */
export default function SectionCard({
  number,
  title,
  help,
  description,
  problemCount = 0,
  isDone = false,
  isOptional = false,
  isCollapsed = false,
  collapsedLabel,
  onOpen,
  children,
}) {
  const titleId = useId();
  const status = sectionStatus({ problemCount, isDone, isOptional });
  return (
    <section className={`section-card ${problemCount > 0 ? 'has-error' : ''}`} aria-labelledby={titleId}>
      <header className="section-card-header">
        <span className="section-number" aria-hidden="true">
          {number}
        </span>
        <h2 id={titleId} className="section-card-title">
          {title}
        </h2>
        {help && <HelpTip label={title}>{help}</HelpTip>}
        <span className={`chip ${TONES[status.tone]}`}>{status.label}</span>
      </header>
      {isCollapsed ? (
        <button type="button" className="section-expand" onClick={onOpen}>
          + {collapsedLabel}
        </button>
      ) : (
        <>
          {description && <p className="hint">{description}</p>}
          {children}
        </>
      )}
    </section>
  );
}
