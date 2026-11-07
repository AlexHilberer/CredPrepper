import { useState } from 'react';
import { exampleCard, exampleFields, OPTION_EXAMPLES } from './optionExamples.js';
import QuestionCard from '../../domain/question/QuestionCard.jsx';

function Example({ type, example, draft, update }) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <details className="editor-example" onToggle={event => setIsOpen(event.currentTarget.open)}>
      <summary>Example: {example.title}</summary>
      <p className="hint">{example.hint}</p>
      {isOpen && <QuestionCard question={exampleCard(type, example)} isRevealedByDefault isExplanationOpen />}
      <button type="button" className="button button-text" onClick={() => update(exampleFields(draft, type, example))}>
        Use this example
      </button>
    </details>
  );
}

/** Accordions with a worked example for each of the options `ids` of a question type. */
export default function OptionExamples({ type, ids, draft, update }) {
  return OPTION_EXAMPLES[type]
    .filter(example => ids.includes(example.id))
    .map(example => <Example key={example.id} type={type} example={example} draft={draft} update={update} />);
}
