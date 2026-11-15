/** What a person wrote when flagging a question: the reason and, when given, the link. */
export default function FlagReason({ flag }) {
  return (
    <>
      <p className="flag-reason">{flag.reason}</p>
      {flag.link && (
        <a href={flag.link} target="_blank" rel="noopener noreferrer">
          {flag.link}
        </a>
      )}
    </>
  );
}
