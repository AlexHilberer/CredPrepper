const TONES = ['primary', 'success', 'danger', 'warning'];

/** The chip classes for a tone; any other tone (neutral, muted, none) is the plain chip. */
export const chipClass = tone => (TONES.includes(tone) ? `chip chip-${tone}` : 'chip');

/** A small label; `tone` is primary, success, danger or warning. */
export default function Chip({ tone, title, children }) {
  return (
    <span className={chipClass(tone)} title={title}>
      {children}
    </span>
  );
}
