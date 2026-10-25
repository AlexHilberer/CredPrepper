/** A labelled on/off switch; extra props (e.g. `aria-label`, `disabled`) go to the checkbox. */
export default function Switch({ checked, onChange, children, ...inputProps }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={checked} onChange={event => onChange(event.target.checked)} {...inputProps} />
      <span className="switch-track" aria-hidden="true" />
      {children}
    </label>
  );
}
