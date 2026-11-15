import RichText from '../../../shared/ui/RichText.jsx';

/** Labelled rows, one control each: `rows` are `{ key, label, control }`. */
export default function AnswerRows({ rows }) {
  return (
    <div className="answer-rows">
      {rows.map(({ key, label, control }) => (
        <div className="answer-row" key={key}>
          <RichText markdown={label} className="answer-row-label" />
          {control}
        </div>
      ))}
    </div>
  );
}
