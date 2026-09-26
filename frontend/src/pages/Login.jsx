import { useState } from 'react';
import { useAuth } from '../auth.jsx';

function takeAuthError() {
  const params = new URLSearchParams(window.location.search);
  const message = params.get('auth_error');
  if (message) window.history.replaceState(null, '', window.location.pathname);
  return message;
}

function MicrosoftLogin({ error }) {
  return (
    <div className="login-form">
      {error && <p className="message-error" role="alert">{error}</p>}
      <a className="button button-primary" href="/api/auth/entra/login/">Sign in with Microsoft</a>
      <p className="hint">Your work account is registered on your first sign-in.</p>
    </div>
  );
}

function PasswordLogin() {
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
  );
}

export default function Login() {
  const { authMode } = useAuth();
  const [authError] = useState(takeAuthError);

  return (
    <section className="login">
      <h1>Welcome back</h1>
      <p className="login-hint">Sign in to continue</p>
      {authMode !== 'local' && <MicrosoftLogin error={authError} />}
      {authMode !== 'entra' && <PasswordLogin />}
    </section>
  );
}
