import { errorMessage } from '../hooks/action.js';

export default function ErrorNote({ error }) {
  if (!error) return null;
  return (
    <p className="field-error" role="alert">
      {errorMessage(error)}
    </p>
  );
}
