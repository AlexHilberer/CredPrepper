import RichText from '../../../shared/ui/RichText.jsx';

export default function AnswerReveal({ question, isRevealed }) {
  if (!isRevealed) return <p className="hint">Work out your answer, then show the solution to compare.</p>;
  return (
    <div className="answer-box">
      <h3>Answer</h3>
      <RichText markdown={question.answer_text} />
    </div>
  );
}
