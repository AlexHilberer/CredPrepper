import HelpTip from '../../shared/ui/HelpTip.jsx';
import Chip from '../../shared/ui/Chip.jsx';
import { safeUrl, verdictLabel, verdictTone } from './checks.js';

/** The verdict of one check as a chip, with the explanation, the proposed answer and the sources below it. */
export default function CheckResult({ check, isStale = false }) {
  const sources = check.sources.filter(source => safeUrl(source.url));
  return (
    <div className="check-result">
      <div className="check-verdict">
        <Chip tone={verdictTone(check.verdict)}>{verdictLabel(check.verdict)}</Chip>
        {isStale && (
          <span className="hint">
            The question changed since this check.
            <HelpTip label="an outdated check">
              The question was edited after this check, so the result may no longer apply. Check it again.
            </HelpTip>
          </span>
        )}
      </div>
      <details className="check-details">
        <summary>Explanation and sources</summary>
        {check.explanation && <p>{check.explanation}</p>}
        {check.proposed_answer && (
          <p>
            <strong>Proposed answer:</strong> {check.proposed_answer}
          </p>
        )}
        {sources.length > 0 && (
          <ul className="check-sources">
            {sources.map(source => (
              <li key={source.url}>
                <a href={source.url} target="_blank" rel="noreferrer">
                  {source.title || source.url}
                </a>
                {source.quote && <blockquote>{source.quote}</blockquote>}
              </li>
            ))}
          </ul>
        )}
      </details>
    </div>
  );
}
