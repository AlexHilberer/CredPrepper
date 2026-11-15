import { errorMessage } from '../hooks/action.js';
import { FieldError } from './FormBits.jsx';

export default function ErrorNote({ error }) {
  return error ? <FieldError message={errorMessage(error)} /> : null;
}
