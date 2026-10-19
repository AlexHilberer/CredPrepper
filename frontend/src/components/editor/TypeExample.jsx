import { exampleQuestion } from '../../typeExamples.js';
import { TYPE_LABELS } from '../../questionTypes.js';
import QuestionCard from '../QuestionCard.jsx';

/** A working sample of the chosen question type, so people see what they are about to build. */
export default function TypeExample({ type }) {
  return (
    <details className="type-example" open>
      <summary>Example: how a {TYPE_LABELS[type].toLowerCase()} question looks</summary>
      <p className="hint">This is only a sample, nothing is saved. Try it, then write your own question below.</p>
      <QuestionCard key={type} question={{ ...exampleQuestion(type), can_edit: false, can_delete: false }} isRevealedByDefault={false} />
    </details>
  );
}
