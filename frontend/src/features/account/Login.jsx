import { useState } from 'react';
import { useAuth } from '../../shared/session/auth.jsx';
import { SWA_LOGIN_URL } from '../../shared/lib/swaAuth.js';
import Icon from '../../shared/ui/Icon.jsx';

function takeAuthError() {
  const params = new URLSearchParams(window.location.search);
  const message = params.get('auth_error');
  if (message) window.history.replaceState(null, '', window.location.pathname);
  return message;
}

function SwaLogin() {
  return (
    <div className="login-form">
      <a className="button button-primary" href={SWA_LOGIN_URL}>
        Sign in with Entra ID
      </a>
    </div>
  );
}

function EntraLogin({ error }) {
  return (
    <div className="login-form">
      {error && (
        <p className="message-error" role="alert">
          {error}
        </p>
      )}
      <a className="button button-primary" href="/api/auth/entra/login/">
        Sign in with Entra ID
      </a>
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
        Username
        <input
          value={username}
          onChange={event => setUsername(event.target.value)}
          autoComplete="username"
          autoFocus
          required
        />
      </label>
      <label>
        Password
        <input
          type="password"
          value={password}
          onChange={event => setPassword(event.target.value)}
          autoComplete="current-password"
          required
        />
      </label>
      {error && (
        <p className="message-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="button button-primary" disabled={isSubmitting}>
        {isSubmitting ? 'Signing in…' : 'Sign in'}
      </button>
    </form>
  );
}

export default function Login() {
  const { authMode, retry } = useAuth();
  const [authError] = useState(takeAuthError);

  if (authMode === null) {
    return (
      <section className="login">
        <h1>Can't reach the server</h1>
        <p className="login-hint">It may still be waking up. Try again in a moment.</p>
        <button type="button" className="button button-primary" onClick={retry}>
          <Icon name="refresh" />
          Try again
        </button>
      </section>
    );
  }

  return (
    <section className="login">
      <h1>Welcome back</h1>
      <p className="login-hint">Sign in to continue</p>
      {authMode === 'swa' && <SwaLogin />}
      {(authMode === 'entra' || authMode === 'both') && <EntraLogin error={authError} />}
      {(authMode === 'local' || authMode === 'both') && <PasswordLogin />}
    </section>
  );
}
