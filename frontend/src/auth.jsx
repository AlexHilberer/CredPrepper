import { createContext, useContext, useEffect, useState } from 'react';
import { api, AUTH_EXPIRED_EVENT } from './api.js';
import { pause, pollUntil } from './polling.js';
import { nameFromPrincipal, SWA_LOGOUT_URL } from './swaAuth.js';

const WAKE_TIMEOUT_MS = 60_000;
const WAKE_RETRY_MS = 3000;

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined);
  const [authMode, setAuthMode] = useState(undefined);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    async function start() {
      setUser(undefined);
      // A server that was asleep needs a moment: keep asking, and never guess the sign-in method.
      const config = await pollUntil(() => api.authConfig(), { sleep: pause, timeoutMs: WAKE_TIMEOUT_MS, retryMs: WAKE_RETRY_MS });
      if (!config) throw new Error('The server did not answer.');
      const mode = config.auth_mode;
      setAuthMode(mode);
      if (mode !== 'swa') await api.csrf();
      const current = await api.me().catch(() => null);
      setUser(current);
      if (current && mode === 'swa') await syncName(current);
    }

    async function syncName(current) {
      const name = nameFromPrincipal(await (await fetch('/.auth/me')).json());
      if (name && name !== current.display_name) setUser(await api.updateProfile(name));
    }

    start().catch(() => {
      setAuthMode(null);
      setUser(null);
    });
    const expire = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, expire);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, expire);
  }, [attempt]);

  const value = {
    user,
    authMode,
    retry: () => setAttempt(current => current + 1),
    login: async (username, password) => setUser(await api.login(username, password)),
    logout: async () => {
      if (authMode === 'swa') {
        window.location.assign(SWA_LOGOUT_URL);
        return;
      }
      await api.logout();
      setUser(null);
    },
    savePreferences: async changes => {
      const preferences = await api.updatePreferences(changes);
      setUser(current => ({ ...current, preferences }));
    },
    refreshUser: async () => setUser(await api.me()),
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
