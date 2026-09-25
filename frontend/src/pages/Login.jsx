import { useState } from 'react';
import { useAuth } from '../auth.jsx';

export default function Login() {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setIsSubmitting(true);
    setError(null);
    try {
      await login(username, password);
    } catch (loginError) {
      setError(loginError.message);
      setIsSubmitting(false);
    }
  }

  return (
    <section className="login">
      <h1>Welcome back</h1>
      <p className="login-hint">Sign in to continue</p>
      <form className="login-form" onSubmit={handleSubmit}>
        <label>
          username
          <input value={username} onChange={event => setUsername(event.target.value)} autoComplete="username" autoFocus required />
        </label>
        <label>
          password
          <input type="password" value={password} onChange={event => setPassword(event.target.value)} autoComplete="current-password" required />
        </label>
        {error && <p className="message-error" role="alert">{error}</p>}
        <button type="submit" className="button button-primary" disabled={isSubmitting}>{isSubmitting ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </section>
  );
}
